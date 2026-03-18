import json
import re
from pathlib import Path

import pandas as pd

def sql_escape(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float) and pd.isna(v):
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"

def bool_sql(v) -> str:
    return "TRUE" if bool(v) else "FALSE"

def date_sql(v) -> str:
    return "NULL" if v is None or (isinstance(v, float) and pd.isna(v)) else f"DATE {sql_escape(v)}"

def time_sql(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"
    s = str(v)
    if "." in s:
        s = s.split(".", 1)[0]
    return f"CAST({sql_escape(s)} AS TIME)"

def write_inserts(path: Path, statements: list[str]) -> None:
    path.write_text(("\n".join(statements) + ("\n" if statements else "")), encoding="utf-8")

def parse_existing_pais_ids(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[str, int] = {}

    rx_3 = re.compile(
        r"INSERT\s+INTO\s+Pais\s*\([^)]*ContinenteID[^)]*Nombre[^)]*PaisID[^)]*\)\s*VALUES\s*\(\s*NULL\s*,\s*'((?:''|[^'])*)'\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )
    rx_4 = re.compile(
        r"INSERT\s+INTO\s+Pais\s*\([^)]*ContinenteID[^)]*Nombre[^)]*Abreviatura[^)]*PaisID[^)]*\)\s*VALUES\s*\(\s*NULL\s*,\s*'((?:''|[^'])*)'\s*,\s*(?:NULL|'(?:''|[^'])*')\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )

    for line in txt:
        m = rx_4.search(line) or rx_3.search(line)
        if not m:
            continue
        name = m.group(1).replace("''", "'")
        out[name] = int(m.group(2))
    return out

def parse_existing_equipo_ids(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out = {}
    rx = re.compile(r"VALUES\s*\(\s*(\d+)\s*,\s*(?:TRUE|FALSE)\s*,\s*'((?:''|[^'])*)'", re.IGNORECASE)
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        equipo_id = int(m.group(1))
        name = m.group(2).replace("''", "'")
        out[name] = equipo_id
    return out

base_dir = Path("/home/kida/Documents/ProyectosPython")

# Mundial 1986 (recursive per-match folders)
in_dir = base_dir / "sources" / "Mundial" / "partidos" / "FIFA_W_C_1986"
out_dir = base_dir / "scripts" / "Mundial" / "1986"
out_dir.mkdir(parents=True, exist_ok=True)

# Force PartidoID for this dataset/match (per user)
PARTIDO_ID_1986 = 3750191

def partido_id_from_path(p: Path) -> int | None:
    # 1986 folders are non-numeric (e.g. CuartosFinal_ARG_VS_ENG) -> use constant PartidoID
    return PARTIDO_ID_1986

file_rows = []
for p in sorted(in_dir.rglob("alineacion.json")):
    partido_id = partido_id_from_path(p)
    if partido_id is None:
        continue
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for idx, team_blob in enumerate(data):
        file_rows.append({
            "PartidoID": partido_id,
            "TeamIndex": idx,
            **team_blob
        })

teams_df = pd.json_normalize(file_rows, sep=".")
players_df = teams_df[["PartidoID", "TeamIndex", "team_id", "team_name", "lineup"]].explode("lineup").dropna(subset=["lineup"])
player_norm = pd.json_normalize(players_df["lineup"].tolist(), sep=".")
player_norm.index = players_df.index

pl = pd.concat([players_df.drop(columns=["lineup"]), player_norm], axis=1)

# --- Pais  ------------------------------------
countries = (
    pl[["country.name", "country.id"]]
    .dropna(subset=["country.name"])
    .drop_duplicates(subset=["country.name"])
    .rename(columns={"country.name": "Nombre", "country.id": "JsonID"})
    .reset_index(drop=True)
)
countries["JsonID"] = pd.to_numeric(countries["JsonID"], errors="coerce").astype("Int64")

existing_ids = set(pais_map.values())
max_id = max(existing_ids) if existing_ids else 0

new_pais_statements: list[str] = []
for _, r in countries.iterrows():
    nombre = r["Nombre"]
    if nombre in pais_map:
        continue

    cand = r["JsonID"]
    if pd.notna(cand) and int(cand) not in existing_ids:
        pid = int(cand)
    else:
        max_id += 1
        pid = max_id

    pais_map[nombre] = pid
    existing_ids.add(pid)

    new_pais_statements.append(
        "INSERT INTO Pais (ContinenteID, Nombre, PaisID) VALUES "
        f"(NULL, {sql_escape(nombre)}, {pid});"
    )

write_inserts(out_dir / "insert_pais_alineaciones.sql", new_pais_statements)

# --- Jugador ---------------------------------------------------------------
jug = (
    pl[["player_id", "player_name", "player_nickname", "country.name"]]
    .dropna(subset=["player_id", "player_name"])
    .drop_duplicates(subset=["player_id"])
    .rename(columns={
        "player_id": "JugadorID",
        "player_name": "Nombre",
        "player_nickname": "Apodo",
        "country.name": "PaisNombre",
    })
    .reset_index(drop=True)
)
jug["JugadorID"] = pd.to_numeric(jug["JugadorID"], errors="coerce").astype("Int64")
jug["PaisID"] = jug["PaisNombre"].map(pais_map)

jug_statements = [
    "INSERT INTO Jugador (PaisID, Nombre, Apodo, JugadorID) VALUES "
    f"({('NULL' if pd.isna(r['PaisID']) else int(r['PaisID']))}, {sql_escape(r['Nombre'])}, {sql_escape(r['Apodo'])}, {int(r['JugadorID'])});"
    for _, r in jug.iterrows()
    if pd.notna(r["JugadorID"])
]
write_inserts(out_dir / "insert_jugador.sql", jug_statements)

# --- Posicion  --------------------------------------------------
pos_ex = pl[["positions"]].explode("positions").dropna(subset=["positions"])
pos_norm = pd.json_normalize(pos_ex["positions"].tolist(), sep=".")
pos = (
    pos_norm[["position_id", "position"]]
    .dropna(subset=["position_id", "position"])
    .drop_duplicates(subset=["position_id"])
    .rename(columns={"position_id": "PosicionID", "position": "Nombre"})
    .reset_index(drop=True)
)
pos["PosicionID"] = pd.to_numeric(pos["PosicionID"], errors="coerce").astype("Int64")

pos_statements = [
    "INSERT INTO Posicion (PosicionID, Nombre) VALUES "
    f"({int(r['PosicionID'])}, {sql_escape(r['Nombre'])});"
    for _, r in pos.iterrows()
    if pd.notna(r["PosicionID"])
]
write_inserts(out_dir / "insert_posicion.sql", pos_statements)

# --- AlineacionJugadorID + AsignacionAlineacion ----------------------------
pl_pos = pl[["PartidoID", "TeamIndex", "team_id", "team_name", "player_id", "jersey_number", "positions"]].explode("positions")
pl_pos = pl_pos.dropna(subset=["positions", "player_id"])

pos_stint = pd.json_normalize(pl_pos["positions"].tolist(), sep=".")
pos_stint.index = pl_pos.index
st = pd.concat([pl_pos.drop(columns=["positions"]), pos_stint], axis=1)

st = st.rename(columns={
    "player_id": "JugadorID",
    "jersey_number": "NumeroCamiseta",
    "position_id": "PosicionID",
    "from": "HoraInicio",
    "to": "HoraFin",
    "from_period": "PeriodoInicio",
    "to_period": "PeriodoFin",
    "end_reason": "RazonFinal",
    "start_reason": "RazonInicio",
    "position": "PosicionNombre",
})

st["PartidoEquipoID"] = st.apply(
    lambda r: int(r["PartidoID"]) * 10 + (1 if int(r["TeamIndex"]) == 0 else 2),
    axis=1,
)
st["AlineacionID"] = (
    st["PartidoID"].astype(int) * 1_000_000_000
    + st["PartidoEquipoID"].astype(int) * 1_000_000
    + st["JugadorID"].astype(int)
).astype("int64")

st["AsignacionID"] = (
    st["AlineacionID"].astype("int64")
    + st["PosicionID"].fillna(0).astype(int) * 10_000
).astype("int64")

def normalize_hora(h):
    if h is None or (isinstance(h, float) and pd.isna(h)):
        return None
    return str(h)

st["HoraInicio"] = st["HoraInicio"].map(normalize_hora)
st["HoraFin"] = st["HoraFin"].map(normalize_hora).fillna("90:00")

st["PeriodoInicio"] = pd.to_numeric(st["PeriodoInicio"], errors="coerce").fillna(1).astype(int)
st["PeriodoFin"] = pd.to_numeric(st["PeriodoFin"], errors="coerce").fillna(st["PeriodoInicio"]).astype(int)

alineacion_statements = [
    "INSERT INTO AlineacionJugadorID (AlineacionID, PartidoEquipoID, NumeroCamiseta, PosicionID, JugadorID) VALUES "
    f"({int(r['AlineacionID'])}, {int(r['PartidoEquipoID'])}, {('NULL' if pd.isna(r['NumeroCamiseta']) else int(r['NumeroCamiseta']))}, {int(r['PosicionID'])}, {int(r['JugadorID'])});"
    for _, r in st.dropna(subset=["PosicionID", "JugadorID"]).iterrows()
]

asignacion_statements = [
    "INSERT INTO AsignacionAlineacion (AsignacionID, AlineacionID, HoraInicio, HoraFin, PeriodoInicio, PeriodoFin, RazonFinal, NuevaPosicionID, RazonInicio) VALUES "
    f"({int(r['AsignacionID'])}, {int(r['AlineacionID'])}, {time_sql(r['HoraInicio'])}, {time_sql(r['HoraFin'])}, {int(r['PeriodoInicio'])}, {int(r['PeriodoFin'])}, "
    f"{sql_escape(r.get('RazonFinal'))}, {int(r['PosicionID'])}, {sql_escape(r.get('RazonInicio'))});"
    for _, r in st.dropna(subset=["PosicionID", "JugadorID"]).iterrows()
]

write_inserts(out_dir / "insert_alineacion_jugador.sql", alineacion_statements)
write_inserts(out_dir / "insert_asignacion_alineacion.sql", asignacion_statements)

print(f"Nuevos equipos: {len(teams_df)}")
print(f"Nuevos jugadores: {len(jug)}")
print(f"Alineaciones nuevas: {len(st)}")
print(f"Scripts guardados en: {out_dir}")

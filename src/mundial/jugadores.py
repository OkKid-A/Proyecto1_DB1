import re
from pathlib import Path

import pandas as pd

def sql_escape(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float) and pd.isna(v):
        return "NULL"
    return "'" + str(v).replace("'", "''") + "'"

def write_inserts(path: Path, statements: list[str]) -> None:
    path.write_text(("\n".join(statements) + ("\n" if statements else "")), encoding="utf-8")

def stable_id(name: str, salt: int, mod: int = 2_000_000_000) -> int:
    s = (str(name or "").strip().lower() + f"::{salt}").encode("utf-8", errors="ignore")
    h = 0
    for b in s:
        h = (h * 131 + b) % mod
    return int(h) if h != 0 else salt

def norm_name(s: str) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)) or pd.isna(s):
        return ""
    s = str(s).strip().lower()
    s = s.replace("\ufeff", "")
    s = re.sub(r"\s+", " ", s)
    return s

def parse_existing_pk(sql_path: Path, table: str) -> set[int]:
    if not sql_path.exists():
        return set()
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    rx = re.compile(rf"INSERT\s+INTO\s+{re.escape(table)}\b.*VALUES\s*\(\s*(\d+)\s*,", re.IGNORECASE)
    out: set[int] = set()
    for line in txt:
        m = rx.search(line)
        if m:
            out.add(int(m.group(1)))
    return out

def parse_existing_jugadores_by_name(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    out: dict[str, int] = {}
    lines = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    rx = re.compile(
        r"INSERT\s+INTO\s+Jugador\b.*VALUES\s*\(\s*(?:NULL|\d+)\s*,\s*'((?:''|[^'])*)'\s*,\s*(?:NULL|'(?:''|[^'])*')\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )
    for line in lines:
        m = rx.search(line)
        if not m:
            continue
        nombre = m.group(1).replace("''", "'")
        jid = int(m.group(2))
        key = norm_name(nombre)
        if key and key not in out:
            out[key] = jid
    return out

def parse_pais_by_code_guess(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[str, int] = {}

    rx_code = re.compile(r"'([A-Z]{3})'\s*,\s*(\d+)\s*\)\s*;", re.IGNORECASE)
    for line in txt:
        m = rx_code.search(line)
        if m:
            code = m.group(1).upper()
            pid = int(m.group(2))
            out[code] = pid
    return out

base_dir = Path("/home/kida/Documents/ProyectosPython")
csv_players = base_dir / "sources" / "Mundial" / "WorldCupPlayers.csv"

out_dir = base_dir / "scripts" / "Mundial"
out_dir.mkdir(parents=True, exist_ok=True)

scripts_dir = base_dir / "scripts"
champions_scripts_dir = scripts_dir / "Champions"
laliga_scripts_dir = scripts_dir / "LaLiga"

existing_jugador_ids = set()
existing_jugador_ids |= parse_existing_pk(scripts_dir / "insert_jugador.sql", "Jugador")
existing_jugador_ids |= parse_existing_pk(champions_scripts_dir / "insert_jugador.sql", "Jugador")
existing_jugador_ids |= parse_existing_pk(laliga_scripts_dir / "insert_jugador.sql", "Jugador")
existing_jugador_ids |= parse_existing_pk(out_dir / "insert_jugador.sql", "Jugador")

existing_alineacion_jugador_ids = set()
existing_alineacion_jugador_ids |= parse_existing_pk(scripts_dir / "insert_alineacion_jugador.sql", "AlineacionJugador")
existing_alineacion_jugador_ids |= parse_existing_pk(champions_scripts_dir / "insert_alineacion_jugador.sql", "AlineacionJugador")
existing_alineacion_jugador_ids |= parse_existing_pk(laliga_scripts_dir / "insert_alineacion_jugador.sql", "AlineacionJugador")
existing_alineacion_jugador_ids |= parse_existing_pk(out_dir / "insert_alineacion_jugador.sql", "AlineacionJugador")

jugador_by_name = {}
jugador_by_name |= parse_existing_jugadores_by_name(scripts_dir / "insert_jugador.sql")
jugador_by_name |= parse_existing_jugadores_by_name(champions_scripts_dir / "insert_jugador.sql")
jugador_by_name |= parse_existing_jugadores_by_name(laliga_scripts_dir / "insert_jugador.sql")
jugador_by_name |= parse_existing_jugadores_by_name(out_dir / "insert_jugador.sql")

pais_by_code = parse_pais_by_code_guess(scripts_dir / "insert_pais.sql")

dfp = pd.read_csv(csv_players, dtype=str, keep_default_na=False, na_values=[""])
dfp = dfp.replace({r"^\s*$": pd.NA}, regex=True).dropna(how="all").copy()

for c in ["MatchID", "Team Initials", "Player Name", "Position"]:
    if c in dfp.columns:
        dfp[c] = (
            dfp[c]
            .astype("string")
            .str.replace("\ufeff", "", regex=False)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

dfp["MatchID"] = pd.to_numeric(dfp["MatchID"], errors="coerce").astype("Int64")
dfp["TeamInitials"] = dfp.get("Team Initials", pd.Series(dtype="string")).astype("string").str.upper().str.strip()
dfp["PlayerName"] = dfp.get("Player Name", pd.Series(dtype="string")).astype("string").str.strip()

# --- Jugador (dedupe by normalized name) -----------------------------------
players_unique = (
    dfp[["TeamInitials", "PlayerName"]]
    .dropna(subset=["PlayerName"])
    .drop_duplicates(subset=["TeamInitials", "PlayerName"])
    .copy()
)

def jugador_id_for(row) -> int:
    key = f"{norm_name(row['PlayerName'])}||{str(row.get('TeamInitials') or '').upper()}"
    return stable_id(key, salt=800_000_001)

players_unique["NombreKey"] = players_unique["PlayerName"].map(norm_name)
players_unique["PaisID"] = players_unique["TeamInitials"].map(lambda x: pais_by_code.get(str(x), pd.NA))
players_unique["JugadorID"] = players_unique.apply(jugador_id_for, axis=1)

players_unique["JugadorID"] = players_unique.apply(
    lambda r: jugador_by_name.get(r["NombreKey"], int(r["JugadorID"])) if r["NombreKey"] else int(r["JugadorID"]),
    axis=1,
)
for _, r in players_unique.iterrows():
    if r["NombreKey"] and r["NombreKey"] not in jugador_by_name:
        jugador_by_name[r["NombreKey"]] = int(r["JugadorID"])

jugador_new = players_unique[
    ~players_unique["JugadorID"].astype(int).isin(existing_jugador_ids)
    & ~players_unique["NombreKey"].map(lambda k: k in parse_existing_jugadores_by_name(out_dir / "insert_jugador.sql"))
]

jugador_statements = [
    "INSERT INTO Jugador (PaisID, Nombre, Apodo, JugadorID) VALUES "
    f"({('NULL' if pd.isna(r['PaisID']) else int(r['PaisID']))}, {sql_escape(r['PlayerName'])}, NULL, {int(r['JugadorID'])});"
    for _, r in jugador_new.iterrows()
]
write_inserts(out_dir / "insert_jugador.sql", jugador_statements)

# --- AlineacionJugador --------------------------------
alineacion_rows = dfp.dropna(subset=["MatchID", "PlayerName"]).copy()
alineacion_rows["NombreKey"] = alineacion_rows["PlayerName"].map(norm_name)
alineacion_rows["JugadorID"] = alineacion_rows["NombreKey"].map(lambda k: jugador_by_name.get(k))
missing = alineacion_rows["JugadorID"].isna()
alineacion_rows.loc[missing, "JugadorID"] = alineacion_rows.loc[missing].apply(
    lambda r: stable_id(f"{norm_name(r['PlayerName'])}||{str(r.get('TeamInitials') or '').upper()}", salt=800_000_001),
    axis=1,
)

def alineacion_jugador_id(r) -> int:
    return stable_id(f"{int(r['MatchID'])}||{int(r['JugadorID'])}||{str(r.get('TeamInitials') or '')}", salt=810_000_001)

alineacion_rows["AlineacionJugadorID"] = alineacion_rows.apply(alineacion_jugador_id, axis=1)
alineacion_rows = alineacion_rows.drop_duplicates(subset=["AlineacionJugadorID"])

alineacion_new = alineacion_rows[~alineacion_rows["AlineacionJugadorID"].astype(int).isin(existing_alineacion_jugador_ids)]

alineacion_statements = [
    "INSERT INTO AlineacionJugador (AlineacionJugadorID, PartidoID, JugadorID) VALUES "
    f"({int(r['AlineacionJugadorID'])}, {int(r['MatchID'])}, {int(r['JugadorID'])});"
    for _, r in alineacion_new.iterrows()
]
write_inserts(out_dir / "insert_alineacion_jugador.sql", alineacion_statements)

print(f"Filas WorldCupPlayers: {len(dfp)}")
print(f"Jugadores nuevos: {len(jugador_new)}")
print(f"AlineacionJugador nuevos: {len(alineacion_new)}")
print(f"Scripts guardados en: {out_dir}")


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
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NA or pd.isna(v):
        return "NULL"
    return "TRUE" if bool(v) else "FALSE"

def date_sql(v) -> str:
    return "NULL" if v is None or (isinstance(v, float) and pd.isna(v)) else f"DATE {sql_escape(v)}"

def time_sql(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"
    s = str(v).strip()
    if "." in s:
        s = s.split(".", 1)[0]
    return f"CAST({sql_escape(s)} AS TIME)"

def write_inserts(path: Path, statements: list[str]) -> None:
    path.write_text(("\n".join(statements) + ("\n" if statements else "")), encoding="utf-8")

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

def parse_existing_pais(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[str, int] = {}
    rx = re.compile(
        r"INSERT\s+INTO\s+Pais\b.*VALUES\s*\(\s*NULL\s*,\s*'((?:''|[^'])*)'\s*,\s*(?:NULL\s*,\s*)?(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        out[m.group(1).replace("''", "'")] = int(m.group(2))
    return out

def parse_existing_temporadas(sql_path: Path) -> dict[tuple[int, str], int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[tuple[int, str], int] = {}
    rx = re.compile(
        r"INSERT\s+INTO\s+Temporada\b.*VALUES\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*'((?:''|[^'])*)'\s*\)\s*;",
        re.IGNORECASE,
    )
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        tid = int(m.group(1))
        cid = int(m.group(2))
        nombre = m.group(3).replace("''", "'")
        out[(cid, nombre)] = tid
    return out

def stable_id(name: str, salt: int, mod: int = 1_000_000_000) -> int:
    s = (str(name or "").strip().lower() + f"::{salt}").encode("utf-8", errors="ignore")
    h = 0
    for b in s:
        h = (h * 131 + b) % mod
    return int(h) if h != 0 else salt

def parse_datetime_field(s: str) -> tuple[str | None, str | None]:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return (None, None)
    s = str(s).strip().strip('"')
    if not s:
        return (None, None)
    parts = [p.strip() for p in s.split("-", 1)]
    if len(parts) != 2:
        return (None, None)
    date_part, time_part = parts[0].strip(), parts[1].strip()
    dt = pd.to_datetime(date_part, errors="coerce", dayfirst=True)
    if pd.isna(dt):
        return (None, time_part or None)
    return (dt.strftime("%Y-%m-%d"), time_part.split()[0] if time_part else None)

def extract_ref_name_and_country(ref: str) -> tuple[str | None, str | None]:
    if ref is None or (isinstance(ref, float) and pd.isna(ref)):
        return (None, None)
    ref = str(ref).strip()
    if not ref:
        return (None, None)
    m = re.search(r"\(([^)]+)\)\s*$", ref)
    if not m:
        return (ref, None)
    code = m.group(1).strip()
    name = ref[: m.start()].strip()
    return (name or None, code or None)

# --- paths ---------------------------------------------------------------
base_dir = Path("/home/kida/Documents/ProyectosPython")
csv_path = base_dir / "sources" / "Mundial" / "WorldCupMatches.csv"
csv_path_2022 = base_dir / "sources" / "Mundial" / "Fifa_world_cup_matches_2022.csv"

out_dir = base_dir / "scripts" / "Mundial"
out_dir.mkdir(parents=True, exist_ok=True)

scripts_dir = base_dir / "scripts"
champions_scripts_dir = scripts_dir / "Champions"
laliga_scripts_dir = scripts_dir / "LaLiga"

existing_partido_ids = set()
existing_partido_ids |= parse_existing_pk(scripts_dir / "insert_partido.sql", "Partido")
existing_partido_ids |= parse_existing_pk(champions_scripts_dir / "insert_partido.sql", "Partido")
existing_partido_ids |= parse_existing_pk(laliga_scripts_dir / "insert_partido.sql", "Partido")

existing_partido_equipo_ids = set()
existing_partido_equipo_ids |= parse_existing_pk(scripts_dir / "insert_partido_equipo.sql", "PartidoEquipo")
existing_partido_equipo_ids |= parse_existing_pk(champions_scripts_dir / "insert_partido_equipo.sql", "PartidoEquipo")
existing_partido_equipo_ids |= parse_existing_pk(laliga_scripts_dir / "insert_partido_equipo.sql", "PartidoEquipo")

existing_estadio_ids = set()
existing_estadio_ids |= parse_existing_pk(scripts_dir / "insert_estadio.sql", "Estadio")
existing_estadio_ids |= parse_existing_pk(champions_scripts_dir / "insert_estadio.sql", "Estadio")

existing_arbitro_ids = set()
existing_arbitro_ids |= parse_existing_pk(scripts_dir / "insert_arbitro.sql", "Arbitro")
existing_arbitro_ids |= parse_existing_pk(champions_scripts_dir / "insert_arbitro.sql", "Arbitro")

existing_etapa_ids = set()
existing_etapa_ids |= parse_existing_pk(scripts_dir / "insert_etapa_competicion.sql", "EtapaCompeticion")
existing_etapa_ids |= parse_existing_pk(champions_scripts_dir / "insert_etapa_competicion.sql", "EtapaCompeticion")

existing_equipo_ids = set()
existing_equipo_ids |= parse_existing_pk(scripts_dir / "insert_equipo.sql", "Equipo")
existing_equipo_ids |= parse_existing_pk(champions_scripts_dir / "insert_equipo.sql", "Equipo")

existing_ciudad_ids = set()
existing_ciudad_ids |= parse_existing_pk(scripts_dir / "insert_ciudad.sql", "Ciudad")
existing_ciudad_ids |= parse_existing_pk(champions_scripts_dir / "insert_ciudad.sql", "Ciudad")

existing_temporada_ids = set()
existing_temporada_ids |= parse_existing_pk(scripts_dir / "insert_temporada.sql", "Temporada")
existing_temporada_ids |= parse_existing_pk(champions_scripts_dir / "insert_temporada.sql", "Temporada")
existing_temporada_ids |= parse_existing_pk(laliga_scripts_dir / "insert_temporada.sql", "Temporada")

temporada_by_comp_nombre = {}
temporada_by_comp_nombre |= parse_existing_temporadas(out_dir / "insert_temporada.sql")
temporada_by_comp_nombre |= parse_existing_temporadas(scripts_dir / "insert_temporada.sql")
temporada_by_comp_nombre |= parse_existing_temporadas(champions_scripts_dir / "insert_temporada.sql")
temporada_by_comp_nombre |= parse_existing_temporadas(laliga_scripts_dir / "insert_temporada.sql")

pais_by_name = parse_existing_pais(scripts_dir / "insert_pais.sql")

df = pd.read_csv(csv_path, dtype=str, keep_default_na=False, na_values=[""])
df = df.replace({r"^\s*$": pd.NA}, regex=True)

df = df.dropna(how="all").copy()

for c in ["Stage", "Stadium", "City", "Home Team Name", "Away Team Name", "Referee", "Home Team Initials", "Away Team Initials", "Datetime"]:
    if c in df.columns:
        df[c] = (
            df[c]
            .astype("string")
            .str.replace("\ufeff", "", regex=False)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

def grupo_from_stage(stage: str):
    if stage is None or (isinstance(stage, float) and pd.isna(stage)) or pd.isna(stage):
        return pd.NA
    s = str(stage).strip()
    if len(s) < 5 or s[:5].lower() != "group":
        return pd.NA

    parts = s.split()
    return parts[1] if len(parts) >= 2 and parts[1] else pd.NA

df["Grupo"] = df["Stage"].map(grupo_from_stage)

parsed = df["Datetime"].map(parse_datetime_field)
df["Fecha"] = parsed.map(lambda t: t[0])
df["HoraInicio"] = parsed.map(lambda t: t[1])

df["Year"] = pd.to_numeric(df["Year"], errors="coerce").astype("Int64")
df["MatchID"] = pd.to_numeric(df["MatchID"], errors="coerce").astype("Int64")

df["HomeGoals"] = pd.to_numeric(df.get("Home Team Goals"), errors="coerce").fillna(0).astype(int)
df["AwayGoals"] = pd.to_numeric(df.get("Away Team Goals"), errors="coerce").fillna(0).astype(int)

# --- Ciudad ---------------------------------------------------------------
ciudad = (
    df[["City"]]
    .dropna(subset=["City"])
    .drop_duplicates(subset=["City"])
    .rename(columns={"City": "Nombre"})
    .reset_index(drop=True)
)

ciudad["CiudadID"] = ciudad["Nombre"].map(lambda n: stable_id(n, salt=700_000_001, mod=2_000_000_000))
ciudad_new = ciudad[~ciudad["CiudadID"].astype(int).isin(existing_ciudad_ids)]

ciudad_statements = [
    "INSERT INTO Ciudad (PaisID, Nombre, CiudadID) VALUES "
    f"(NULL, {sql_escape(r['Nombre'])}, {int(r['CiudadID'])});"
    for _, r in ciudad_new.iterrows()
]
write_inserts(out_dir / "insert_ciudad.sql", ciudad_statements)

ciudad_name_to_id = dict(zip(ciudad["Nombre"], ciudad["CiudadID"].astype(int)))

# --- Estadio --------------------------------------
estadio = (
    df[["Stadium", "City"]]
    .dropna(subset=["Stadium"])
    .drop_duplicates(subset=["Stadium", "City"])
    .rename(columns={"Stadium": "Nombre"})
    .reset_index(drop=True)
)

estadio["CiudadID"] = estadio["City"].map(ciudad_name_to_id)
estadio["EstadioID"] = estadio.apply(
    lambda r: stable_id(f"{r['Nombre']}||{r['City']}", salt=710_000_001, mod=2_000_000_000),
    axis=1,
)

estadio_new = estadio[~estadio["EstadioID"].astype(int).isin(existing_estadio_ids)]
estadio_statements = [
    "INSERT INTO Estadio (EstadioID, Nombre, CIudadID, PaisID) VALUES "
    f"({int(r['EstadioID'])}, {sql_escape(r['Nombre'])}, {('NULL' if pd.isna(r['CiudadID']) else int(r['CiudadID']))}, NULL);"
    for _, r in estadio_new.iterrows()
]
write_inserts(out_dir / "insert_estadio.sql", estadio_statements)

estadio_name_to_id = dict(zip(estadio["Nombre"], estadio["EstadioID"].astype(int)))

# --- EtapaCompeticion ------------------------------------------------------
etapa = (
    df[["Stage"]]
    .dropna(subset=["Stage"])
    .drop_duplicates(subset=["Stage"])
    .rename(columns={"Stage": "Nombre"})
    .reset_index(drop=True)
)
etapa["EtapaID"] = etapa["Nombre"].map(lambda n: stable_id(n, salt=720_000_001, mod=2_000_000_000))
etapa_new = etapa[~etapa["EtapaID"].astype(int).isin(existing_etapa_ids)]

etapa_statements = [
    "INSERT INTO EtapaCompeticion (EtapaID, Nombre) VALUES "
    f"({int(r['EtapaID'])}, {sql_escape(r['Nombre'])});"
    for _, r in etapa_new.iterrows()
]
write_inserts(out_dir / "insert_etapa_competicion.sql", etapa_statements)

etapa_name_to_id = dict(zip(etapa["Nombre"], etapa["EtapaID"].astype(int)))

# --- Arbitro ---------------------------------------------------------------
ref = df[["Referee"]].dropna(subset=["Referee"]).drop_duplicates(subset=["Referee"]).copy()

_ref_pairs = [extract_ref_name_and_country(x) for x in ref["Referee"].tolist()]
ref[["Nombre", "PaisCode"]] = pd.DataFrame(_ref_pairs, index=ref.index)

ref["ArbitroID"] = ref["Referee"].map(lambda n: stable_id(n, salt=730_000_001, mod=2_000_000_000))

ref_new = ref[~ref["ArbitroID"].astype(int).isin(existing_arbitro_ids)]
arb_statements = [
    "INSERT INTO Arbitro (ArbitroID, Nombre, PaisID) VALUES "
    f"({int(r['ArbitroID'])}, {sql_escape(r['Nombre'])}, NULL);"
    for _, r in ref_new.iterrows()
]
write_inserts(out_dir / "insert_arbitro.sql", arb_statements)

ref_field_to_id = dict(zip(ref["Referee"], ref["ArbitroID"].astype(int)))

# --- Equipo  ---------------------------------------------
home = df[["Home Team Name", "Home Team Initials"]].rename(columns={"Home Team Name": "Nombre", "Home Team Initials": "Abreviatura"})
away = df[["Away Team Name", "Away Team Initials"]].rename(columns={"Away Team Name": "Nombre", "Away Team Initials": "Abreviatura"})
teams = pd.concat([home, away], ignore_index=True).dropna(subset=["Nombre"]).drop_duplicates(subset=["Nombre"]).copy()

teams["EquipoID"] = teams["Nombre"].map(lambda n: stable_id(n, salt=740_000_001, mod=2_000_000_000))
teams["EsJuvenil"] = False
teams["GeneroID"] = 1
teams["PaisID"] = pd.NA

teams_new = teams[~teams["EquipoID"].astype(int).isin(existing_equipo_ids)]
equipo_statements = [
    "INSERT INTO Equipo (EquipoID, EsJuvenil, Nombre, EstadoID, PaisID, GeneroID, Abreviatura) VALUES "
    f"({int(r['EquipoID'])}, {bool_sql(r['EsJuvenil'])}, {sql_escape(r['Nombre'])}, NULL, NULL, {int(r['GeneroID'])}, {sql_escape(r['Abreviatura'])});"
    for _, r in teams_new.iterrows()
]
write_inserts(out_dir / "insert_equipo.sql", equipo_statements)

equipo_name_to_id = dict(zip(teams["Nombre"], teams["EquipoID"].astype(int)))

# --- Temporada -------------------
COMPETICION_ID = 43
years = (
    df[["Year"]]
    .dropna(subset=["Year"])
    .drop_duplicates(subset=["Year"])
    .copy()
)
years["Nombre"] = years["Year"].astype(int).astype(str)

def get_or_create_temporada_id(nombre: str, next_id_ref: dict) -> int:
    key = (COMPETICION_ID, nombre)
    if key in temporada_by_comp_nombre:
        return int(temporada_by_comp_nombre[key])
    next_id_ref["v"] += 1
    tid = next_id_ref["v"]
    temporada_by_comp_nombre[key] = tid
    return tid

max_temp = max(existing_temporada_ids) if existing_temporada_ids else 0
for (_, _nombre), tid in temporada_by_comp_nombre.items():
    if tid > max_temp:
        max_temp = tid
next_id_ref = {"v": max_temp}

years["TemporadaID"] = years["Nombre"].map(lambda n: get_or_create_temporada_id(n, next_id_ref))

to_insert = []
for _, r in years.iterrows():
    key = (COMPETICION_ID, r["Nombre"])
    tid = int(temporada_by_comp_nombre[key])
    if tid in existing_temporada_ids:
        continue
    if tid <= max(existing_temporada_ids) if existing_temporada_ids else False:
        continue
    to_insert.append((tid, r["Nombre"]))

temporada_statements = [
    "INSERT INTO Temporada (TemporadaID, CompeticionID, Nombre) VALUES "
    f"({int(tid)}, {COMPETICION_ID}, {sql_escape(nombre)});"
    for tid, nombre in to_insert
]
write_inserts(out_dir / "insert_temporada.sql", temporada_statements)

year_to_temporadaid = dict(zip(years["Year"].astype(int), years["TemporadaID"].astype(int)))

# --- Partido ---------------------------------------------------------------
partido = pd.DataFrame({
    "PartidoID": df["MatchID"],
    "Nombre": df["Stage"].fillna("Match"),
    "Fecha": df["Fecha"],
    "HoraInicio": df["HoraInicio"],
    "EtapaID": df["Stage"].map(etapa_name_to_id),
    "EstadioID": df["Stadium"].map(estadio_name_to_id),
    "TemporadaID": df["Year"].map(lambda y: year_to_temporadaid.get(int(y)) if pd.notna(y) else pd.NA),
    "ArbitroID": df["Referee"].map(ref_field_to_id),
    "Grupo": df["Grupo"],
}).dropna(subset=["PartidoID", "Fecha", "HoraInicio", "TemporadaID"]).drop_duplicates(subset=["PartidoID"])

partido_new = partido[~partido["PartidoID"].astype(int).isin(existing_partido_ids)]

partido_statements = [
    "INSERT INTO Partido (PartidoID, Nombre, Fecha, HoraInicio, Jornada, EtapaID, EstadioID, TemporadaID, ArbitroID, Grupo) VALUES "
    f"({int(r['PartidoID'])}, {sql_escape(r['Nombre'])}, {date_sql(r['Fecha'])}, {time_sql(r['HoraInicio'])}, "
    "NULL, "
    f"{('NULL' if pd.isna(r['EtapaID']) else int(r['EtapaID']))}, "
    f"{('NULL' if pd.isna(r['EstadioID']) else int(r['EstadioID']))}, "
    f"{int(r['TemporadaID'])}, "
    f"{('NULL' if pd.isna(r['ArbitroID']) else int(r['ArbitroID']))}, "
    f"{sql_escape(r['Grupo'])}"
    ");"
    for _, r in partido_new.iterrows()
]
write_inserts(out_dir / "insert_partido.sql", partido_statements)

# --- PartidoEquipo ---------------------------------------------------------
pe_rows = []
for _, r in df.dropna(subset=["MatchID"]).iterrows():
    mid = int(r["MatchID"])
    if mid in existing_partido_ids:
        pass

    home_name = r.get("Home Team Name")
    away_name = r.get("Away Team Name")
    if pd.isna(home_name) or pd.isna(away_name):
        continue

    home_id = equipo_name_to_id.get(str(home_name))
    away_id = equipo_name_to_id.get(str(away_name))
    if home_id is None or away_id is None:
        continue

    pe_rows.append({
        "PartidoEquipoID": mid * 10 + 1,
        "PartidoID": mid,
        "EquipoID": int(home_id),
        "CoachID": pd.NA,
        "EsVisitante": False,
        "Goles": int(r.get("HomeGoals", 0) or 0),
    })
    pe_rows.append({
        "PartidoEquipoID": mid * 10 + 2,
        "PartidoID": mid,
        "EquipoID": int(away_id),
        "CoachID": pd.NA,
        "EsVisitante": True,
        "Goles": int(r.get("AwayGoals", 0) or 0),
    })

partido_equipo = pd.DataFrame(pe_rows).drop_duplicates(subset=["PartidoEquipoID"])
partido_equipo_new = partido_equipo[~partido_equipo["PartidoEquipoID"].astype(int).isin(existing_partido_equipo_ids)]

pe_statements = [
    "INSERT INTO PartidoEquipo ("
    "PartidoEquipoID, PenalesExitosos, TarjetasAmarillas, Tiros, EsVisitante, "
    "Asistencias, Corners, Posesion, PasesExitosos, GolesFueraA, "
    "GolesPrevenidos, TirosLibres, TarjetasRojas, TirosFueraA, Autogoles, Pases, "
    "FormacionID, Centros, TirosAPuerta, Goles, Faltas, Offsides, CentrosExitosos, "
    "PartidoID, CoachID, EquipoID"
    ") VALUES ("
    f"{int(r['PartidoEquipoID'])}, "
    "NULL, NULL, NULL, "
    f"{bool_sql(r['EsVisitante'])}, "
    "NULL, NULL, NULL, NULL, NULL, "
    "NULL, NULL, NULL, NULL, NULL, NULL, "
    "NULL, NULL, NULL, "
    f"{int(r['Goles'])}, "
    "NULL, NULL, NULL, "
    f"{int(r['PartidoID'])}, "
    "NULL, "
    f"{int(r['EquipoID'])}"
    ");"
    for _, r in partido_equipo_new.iterrows()
]
write_inserts(out_dir / "insert_partido_equipo.sql", pe_statements)

print(f"Filas leidas: {len(df)}")
print(f"Partidos nuevos: {len(partido_new)} ")
print(f"PartidoEquipo nuevos: {len(partido_equipo_new)}")
print(f"Scripts guardados en: {out_dir}")

# ===================== FIFA 2022=======================

def norm_key(s: str) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)) or pd.isna(s):
        return ""
    s = str(s).replace("\ufeff", "").strip()
    s = re.sub(r"\s+", " ", s)
    return s.casefold()

def derive_abbrev_from_name(team: str) -> str | None:
    if team is None or (isinstance(team, float) and pd.isna(team)) or pd.isna(team):
        return None
    t = str(team).strip()
    if not t:
        return None
    if re.fullmatch(r"[A-Z]{3}", t):
        return t
    if " " not in t and len(t) >= 3:
        return t[:3].upper()
    return None

def parse_date_2022(s: str) -> str | None:
    if s is None or (isinstance(s, float) and pd.isna(s)) or pd.isna(s):
        return None
    s = str(s).strip()
    if not s:
        return None
    dt = pd.to_datetime(s, errors="coerce", dayfirst=True)
    if pd.isna(dt):
        dt = pd.to_datetime(s, format="%d %b %Y", errors="coerce")
    return None if pd.isna(dt) else dt.strftime("%Y-%m-%d")

def parse_hour_2022(s: str) -> str | None:
    if s is None or (isinstance(s, float) and pd.isna(s)) or pd.isna(s):
        return None
    s = str(s).strip()
    if not s:
        return None
    s = re.sub(r"\s+", "", s)
    if re.fullmatch(r"\d{1,2}:\d{2}", s):
        return f"{s}:00"
    if re.fullmatch(r"\d{1,2}:\d{2}:\d{2}", s):
        return s
    return None

def parse_equipo_nombre_to_id(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    out: dict[str, int] = {}
    lines = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    rx = re.compile(
        r"INSERT\s+INTO\s+Equipo\b.*VALUES\s*\(\s*(\d+)\s*,\s*(?:TRUE|FALSE)\s*,\s*'((?:''|[^'])*)'\s*,",
        re.IGNORECASE,
    )
    for line in lines:
        m = rx.search(line)
        if not m:
            continue
        eid = int(m.group(1))
        nombre = m.group(2).replace("''", "'")
        k = norm_key(nombre)
        if k and k not in out:
            out[k] = eid
    return out

equipo_nombre_to_id: dict[str, int] = {}
equipo_nombre_to_id |= parse_equipo_nombre_to_id(out_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(scripts_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(champions_scripts_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(laliga_scripts_dir / "insert_equipo.sql")


if csv_path_2022.exists():
    df22 = pd.read_csv(csv_path_2022, dtype=str, keep_default_na=False, na_values=[""])
    df22 = df22.replace({r"^\s*$": pd.NA}, regex=True).dropna(how="all").copy()

    for c in ["team1", "team2", "date", "hour", "category"]:
        if c in df22.columns:
            df22[c] = (
                df22[c]
                .astype("string")
                .str.replace("\ufeff", "", regex=False)
                .str.strip()
                .str.replace(r"\s+", " ", regex=True)
            )

    num_cols = [
        "number of goals team1", "number of goals team2",
        "yellow cards team1", "yellow cards team2",
        "red cards team1", "red cards team2",
        "fouls against team1", "fouls against team2",
        "offsides team1", "offsides team2",
        "passes team1", "passes team2",
        "passes completed team1", "passes completed team2",
        "crosses team1", "crosses team2",
        "crosses completed team1", "crosses completed team2",
        "corners team1", "corners team2",
        "free kicks team1", "free kicks team2",
        "penalties scored team1", "penalties scored team2",
        "goal preventions team1", "goal preventions team2",
        "own goals team1", "own goals team2",
        "total attempts team1", "total attempts team2",
        "on target attempts team1", "on target attempts team2",
        "off target attempts team1", "off target attempts team2",
    ]
    for c in num_cols:
        if c in df22.columns:
            df22[c] = pd.to_numeric(df22[c], errors="coerce").astype("Int64")

    def parse_pct(x):
        if x is None or (isinstance(x, float) and pd.isna(x)) or pd.isna(x):
            return pd.NA
        s = str(x).strip().replace("%", "")
        return pd.to_numeric(s, errors="coerce")

    if "possession team1" in df22.columns:
        df22["possession team1"] = df22["possession team1"].map(parse_pct).astype("Int64")
    if "possession team2" in df22.columns:
        df22["possession team2"] = df22["possession team2"].map(parse_pct).astype("Int64")

    df22["Fecha"] = df22["date"].map(parse_date_2022)
    df22["HoraInicio"] = df22["hour"].map(parse_hour_2022)
    df22["Stage"] = df22["category"]

    df22["Grupo"] = df22["Stage"].map(grupo_from_stage)
    df22["Year"] = 2022

    # --- Equipo-----------------
    teams22 = (
        pd.concat(
            [
                df22[["team1"]].rename(columns={"team1": "Nombre"}),
                df22[["team2"]].rename(columns={"team2": "Nombre"}),
            ],
            ignore_index=True,
        )
        .dropna(subset=["Nombre"])
        .drop_duplicates(subset=["Nombre"])
        .copy()
    )

    teams22["NombreKey"] = teams22["Nombre"].map(norm_key)
    teams22["EquipoID"] = teams22["Nombre"].map(lambda n: stable_id(n, salt=740_000_001, mod=2_000_000_000))
    teams22["Abreviatura"] = teams22["Nombre"].map(derive_abbrev_from_name)
    teams22["EsJuvenil"] = False
    teams22["GeneroID"] = 1

    teams22["EquipoID"] = teams22.apply(
        lambda r: equipo_nombre_to_id.get(r["NombreKey"], int(r["EquipoID"])) if r["NombreKey"] else int(r["EquipoID"]),
        axis=1,
    )

    teams22_new = teams22[~teams22["NombreKey"].map(lambda k: k in equipo_nombre_to_id)]
    for _, r in teams22_new.iterrows():
        if r["NombreKey"]:
            equipo_nombre_to_id[r["NombreKey"]] = int(r["EquipoID"])

    equipo_statements_22 = [
        "INSERT INTO Equipo (EquipoID, EsJuvenil, Nombre, EstadoID, PaisID, GeneroID, Abreviatura) VALUES "
        f"({int(r['EquipoID'])}, {bool_sql(r['EsJuvenil'])}, {sql_escape(r['Nombre'])}, NULL, NULL, {int(r['GeneroID'])}, {sql_escape(r['Abreviatura'])});"
        for _, r in teams22_new.iterrows()
        if int(r["EquipoID"]) not in existing_equipo_ids
    ]
    
    write_inserts(out_dir / "insert_equipo_2022.sql", equipo_statements_22)

    equipo22_name_to_id = {str(n): int(eid) for n, eid in zip(teams22["Nombre"], teams22["EquipoID"].astype(int))}
    def equipo_id_from_name(n: str) -> int | None:
        if n is None or (isinstance(n, float) and pd.isna(n)) or pd.isna(n):
            return None
        k = norm_key(n)
        return equipo_nombre_to_id.get(k) or equipo22_name_to_id.get(str(n))

    # --- Partido  -------------------------------------------
    def partido_id_22(r) -> int:
        key = f"{r['Fecha']}||{r['HoraInicio']}||{r['Stage']}||{r['team1']}||{r['team2']}"
        return stable_id(key, salt=760_000_001, mod=2_000_000_000)

    df22["PartidoID"] = df22.apply(partido_id_22, axis=1)

    etapa22 = (
        df22[["Stage"]]
        .dropna(subset=["Stage"])
        .drop_duplicates(subset=["Stage"])
        .rename(columns={"Stage": "Nombre"})
        .copy()
    )
    etapa22["EtapaID"] = etapa22["Nombre"].map(lambda n: stable_id(n, salt=720_000_001, mod=2_000_000_000))
    etapa22_new = etapa22[~etapa22["EtapaID"].astype(int).isin(existing_etapa_ids) & ~etapa22["Nombre"].map(lambda n: n in etapa_name_to_id)]
    etapa_statements_22 = [
        "INSERT INTO EtapaCompeticion (EtapaID, Nombre) VALUES "
        f"({int(r['EtapaID'])}, {sql_escape(r['Nombre'])});"
        for _, r in etapa22_new.iterrows()
    ]
    write_inserts(out_dir / "insert_etapa_competicion_2022.sql", etapa_statements_22)
    etapa_name_to_id |= dict(zip(etapa22["Nombre"], etapa22["EtapaID"].astype(int)))

    year_to_temporadaid.setdefault(2022, year_to_temporadaid.get(2022) or get_or_create_temporada_id("2022", next_id_ref))

    partido22 = pd.DataFrame({
        "PartidoID": df22["PartidoID"].astype("Int64"),
        "Nombre": df22["Stage"].fillna("Match"),
        "Fecha": df22["Fecha"],
        "HoraInicio": df22["HoraInicio"],
        "EtapaID": df22["Stage"].map(etapa_name_to_id),
        "EstadioID": pd.NA,
        "TemporadaID": year_to_temporadaid.get(2022),
        "ArbitroID": pd.NA,
        "Grupo": df22["Grupo"],
    }).dropna(subset=["PartidoID", "Fecha", "HoraInicio"]).drop_duplicates(subset=["PartidoID"])

    partido22_new = partido22[~partido22["PartidoID"].astype(int).isin(existing_partido_ids)]
    partido_statements_22 = [
        "INSERT INTO Partido (PartidoID, Nombre, Fecha, HoraInicio, Jornada, EtapaID, EstadioID, TemporadaID, ArbitroID, Grupo) VALUES "
        f"({int(r['PartidoID'])}, {sql_escape(r['Nombre'])}, {date_sql(r['Fecha'])}, {time_sql(r['HoraInicio'])}, "
        "NULL, "
        f"{('NULL' if pd.isna(r['EtapaID']) else int(r['EtapaID']))}, "
        "NULL, "
        f"{int(year_to_temporadaid.get(2022))}, "
        "NULL, "
        f"{sql_escape(r['Grupo'])}"
        ");"
        for _, r in partido22_new.iterrows()
    ]
    write_inserts(out_dir / "insert_partido_2022.sql", partido_statements_22)

    # --- PartidoEquipo -------------------------
    pe22 = []
    for _, r in df22.dropna(subset=["PartidoID", "team1", "team2"]).iterrows():
        pid = int(r["PartidoID"])
        t1 = str(r["team1"])
        t2 = str(r["team2"])
        e1 = equipo_id_from_name(t1)
        e2 = equipo_id_from_name(t2)
        if e1 is None or e2 is None:
            continue

        pe22.append({
            "PartidoEquipoID": stable_id(f"{pid}||{e1}", salt=770_000_001, mod=2_000_000_000),
            "PartidoID": pid,
            "EquipoID": int(e1),
            "EsVisitante": False,
            "Goles": int(r.get("number of goals team1") or 0),
            "TarjetasAmarillas": r.get("yellow cards team1"),
            "TarjetasRojas": r.get("red cards team1"),
            "Faltas": r.get("fouls against team1"),
            "Offsides": r.get("offsides team1"),
            "Pases": r.get("passes team1"),
            "PasesExitosos": r.get("passes completed team1"),
            "Centros": r.get("crosses team1"),
            "CentrosExitosos": r.get("crosses completed team1"),
            "Corners": r.get("corners team1"),
            "TirosLibres": r.get("free kicks team1"),
            "PenalesExitosos": r.get("penalties scored team1"),
            "GolesPrevenidos": r.get("goal preventions team1"),
            "Autogoles": r.get("own goals team1"),
            "Tiros": r.get("total attempts team1"),
            "TirosAPuerta": r.get("on target attempts team1"),
            "TirosFueraA": r.get("off target attempts team1"),
            "Posesion": r.get("possession team1"),
            "Asistencias": r.get("assists team1"),
        })
        pe22.append({
            "PartidoEquipoID": stable_id(f"{pid}||{e2}", salt=770_000_001, mod=2_000_000_000),
            "PartidoID": pid,
            "EquipoID": int(e2),
            "EsVisitante": True,
            "Goles": int(r.get("number of goals team2") or 0),
            "TarjetasAmarillas": r.get("yellow cards team2"),
            "TarjetasRojas": r.get("red cards team2"),
            "Faltas": r.get("fouls against team2"),
            "Offsides": r.get("offsides team2"),
            "Pases": r.get("passes team2"),
            "PasesExitosos": r.get("passes completed team2"),
            "Centros": r.get("crosses team2"),
            "CentrosExitosos": r.get("crosses completed team2"),
            "Corners": r.get("corners team2"),
            "TirosLibres": r.get("free kicks team2"),
            "PenalesExitosos": r.get("penalties scored team2"),
            "GolesPrevenidos": r.get("goal preventions team2"),
            "Autogoles": r.get("own goals team2"),
            "Tiros": r.get("total attempts team2"),
            "TirosAPuerta": r.get("on target attempts team2"),
            "TirosFueraA": r.get("off target attempts team2"),
            "Posesion": r.get("possession team2"),
            "Asistencias": r.get("assists team2"),
        })

    pe22_df = pd.DataFrame(pe22).drop_duplicates(subset=["PartidoEquipoID"]).copy()
    pe22_new = pe22_df[~pe22_df["PartidoEquipoID"].astype(int).isin(existing_partido_equipo_ids)]

    def int_or_null(x) -> str:
        if x is None or (isinstance(x, float) and pd.isna(x)) or x is pd.NA or pd.isna(x):
            return "NULL"
        try:
            return str(int(x))
        except Exception:
            return "NULL"

    pe_statements_22 = [
        "INSERT INTO PartidoEquipo ("
        "PartidoEquipoID, PenalesExitosos, TarjetasAmarillas, Tiros, EsVisitante, "
        "Asistencias, Corners, Posesion, PasesExitosos, GolesFueraA, "
        "GolesPrevenidos, TirosLibres, TarjetasRojas, TirosFueraA, Autogoles, Pases, "
        "FormacionID, Centros, TirosAPuerta, Goles, Faltas, Offsides, CentrosExitosos, "
        "PartidoID, CoachID, EquipoID"
        ") VALUES ("
        f"{int(r['PartidoEquipoID'])}, "
        f"{int_or_null(r.get('PenalesExitosos'))}, {int_or_null(r.get('TarjetasAmarillas'))}, {int_or_null(r.get('Tiros'))}, "
        f"{bool_sql(r['EsVisitante'])}, "
        f"{int_or_null(r.get('Asistencias'))}, {int_or_null(r.get('Corners'))}, {int_or_null(r.get('Posesion'))}, {int_or_null(r.get('PasesExitosos'))}, NULL, "
        f"{int_or_null(r.get('GolesPrevenidos'))}, {int_or_null(r.get('TirosLibres'))}, {int_or_null(r.get('TarjetasRojas'))}, {int_or_null(r.get('TirosFueraA'))}, {int_or_null(r.get('Autogoles'))}, {int_or_null(r.get('Pases'))}, "
        "NULL, "
        f"{int_or_null(r.get('Centros'))}, {int_or_null(r.get('TirosAPuerta'))}, "
        f"{int(r['Goles'])}, "
        f"{int_or_null(r.get('Faltas'))}, {int_or_null(r.get('Offsides'))}, {int_or_null(r.get('CentrosExitosos'))}, "
        f"{int(r['PartidoID'])}, "
        "NULL, "
        f"{int(r['EquipoID'])}"
        ");"
        for _, r in pe22_new.iterrows()
    ]
    write_inserts(out_dir / "insert_partido_equipo_2022.sql", pe_statements_22)

    print(f"[FIFA 2022] Filas leidas: {len(df22)}")
    print(f"[FIFA 2022] Equipos nuevos: {len(teams22_new)}")
    print(f"[FIFA 2022] Partidos nuevos: {len(partido22_new)}")
    print(f"[FIFA 2022] PartidoEquipo nuevos: {len(pe22_new)}")



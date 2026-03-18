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
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NA or pd.isna(v):
        return "NULL"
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

def first_or_none(xs):
    if isinstance(xs, list) and xs:
        return xs[0]
    return None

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
        if not m:
            continue
        out.add(int(m.group(1)))
    return out

def parse_existing_coach_ids(sql_path: Path) -> set[int]:
    if not sql_path.exists():
        return set()
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    rx = re.compile(r"INSERT\s+INTO\s+Coach\b.*VALUES\s*\(.*,\s*(\d+)\s*\)\s*;", re.IGNORECASE)
    out: set[int] = set()
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        out.add(int(m.group(1)))
    return out

def norm_pais_nombre(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip()).lower()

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
        name = m.group(1).replace("''", "'")
        out[norm_pais_nombre(name)] = int(m.group(2))
    return out

def existing_pk_any(paths: list[Path], table: str) -> set[int]:
    out: set[int] = set()
    for p in paths:
        out |= parse_existing_pk(p, table)
    return out

base_dir = Path("/home/kida/Documents/ProyectosPython")

in_dir = base_dir / "sources" / "Champions" / "Finales"

out_dir = base_dir / "scripts" / "Mundial" / "Champions"
out_dir.mkdir(parents=True, exist_ok=True)

scripts_dir = base_dir / "scripts"
mundial_scripts_dir = base_dir / "scripts" / "Mundial"
champions_scripts_dir = base_dir / "scripts" / "Champions"
laliga_scripts_dir = base_dir / "scripts" / "LaLiga"

existing_pais_by_name = parse_existing_pais(scripts_dir / "insert_pais.sql")
existing_pais_by_name |= parse_existing_pais(mundial_scripts_dir / "insert_pais.sql")
existing_pais_by_name |= parse_existing_pais(champions_scripts_dir / "insert_pais.sql")
existing_pais_ids = set(existing_pais_by_name.values())

existing_etapa_ids = existing_pk_any(
    [scripts_dir / "insert_etapa_competicion.sql", mundial_scripts_dir / "insert_etapa_competicion.sql"],
    "EtapaCompeticion",
)
existing_arbitro_ids = existing_pk_any(
    [
        scripts_dir / "insert_arbitro.sql",
        mundial_scripts_dir / "insert_arbitro.sql",
        champions_scripts_dir / "insert_arbitro.sql",
    ],
    "Arbitro",
)
existing_coach_ids = set()
existing_coach_ids |= parse_existing_coach_ids(scripts_dir / "insert_coach.sql")
existing_coach_ids |= parse_existing_coach_ids(mundial_scripts_dir / "insert_coach.sql")

existing_equipo_ids = existing_pk_any(
    [scripts_dir / "insert_equipo.sql", mundial_scripts_dir / "insert_equipo.sql"],
    "Equipo",
)
existing_estadio_ids = existing_pk_any(
    [mundial_scripts_dir / "insert_estadio.sql", scripts_dir / "insert_estadio.sql"],
    "Estadio",
)
existing_jugador_ids = existing_pk_any(
    [scripts_dir / "insert_jugador.sql", mundial_scripts_dir / "insert_jugador.sql"],
    "Jugador",
)

existing_temporada_ids = existing_pk_any(
    [scripts_dir / "insert_temporada.sql", mundial_scripts_dir / "insert_temporada.sql"],
    "Temporada",
)

existing_partido_ids = parse_existing_pk(mundial_scripts_dir / "insert_partido.sql", "Partido")
existing_partido_equipo_ids = parse_existing_pk(mundial_scripts_dir / "insert_partido_equipo.sql", "PartidoEquipo")

rows = []
for p in sorted(in_dir.glob("*.json")):
    with p.open("r", encoding="utf-8") as f:
        data = json.load(f)
    for m in data:
        rows.append(m)

matches = pd.json_normalize(rows, sep=".")

# --- Pais  ------------------------------------

def extract_country(series_of_dicts: pd.Series) -> pd.DataFrame:
    s = series_of_dicts.dropna()
    if s.empty:
        return pd.DataFrame(columns=["id", "name"])
    dfc = pd.json_normalize(s.tolist())
    if "id" not in dfc.columns:
        dfc["id"] = pd.NA
    if "name" not in dfc.columns:
        dfc["name"] = pd.NA
    return dfc[["id", "name"]]

pais_from_team_home = extract_country(matches.get("home_team.country", pd.Series(dtype=object)))
pais_from_team_away = extract_country(matches.get("away_team.country", pd.Series(dtype=object)))
pais_from_ref = extract_country(matches.get("referee.country", pd.Series(dtype=object)))
pais_from_stadium = extract_country(matches.get("stadium.country", pd.Series(dtype=object)))

managers_home = matches.get("home_team.managers", pd.Series(dtype=object)).dropna().explode()
managers_away = matches.get("away_team.managers", pd.Series(dtype=object)).dropna().explode()
managers_all = pd.concat([managers_home, managers_away], ignore_index=True).dropna()
pais_from_mgr = pd.DataFrame(columns=["id", "name"])
if not managers_all.empty:
    mgr_df = pd.json_normalize(managers_all.tolist())
    if "country.id" in mgr_df.columns and "country.name" in mgr_df.columns:
        pais_from_mgr = mgr_df[["country.id", "country.name"]].rename(columns={"country.id": "id", "country.name": "name"})

pais = (
    pd.concat([pais_from_team_home, pais_from_team_away, pais_from_ref, pais_from_stadium, pais_from_mgr], ignore_index=True)
    .dropna(subset=["name"])
    .drop_duplicates(subset=["name"])
    .reset_index(drop=True)
)

pais["_NameKey"] = pais["name"].map(norm_pais_nombre)

pais["PaisID"] = pais["_NameKey"].map(existing_pais_by_name)
missing_mask = pais["PaisID"].isna()
pais.loc[missing_mask, "PaisID"] = pd.to_numeric(pais.loc[missing_mask, "id"], errors="coerce")

max_existing = max(existing_pais_ids) if existing_pais_ids else 0
if not pais["PaisID"].dropna().empty:
    max_existing = max(max_existing, int(pais["PaisID"].dropna().max()))

next_id = max_existing + 1
for idx in pais.index[pais["PaisID"].isna()]:
    pais.at[idx, "PaisID"] = next_id
    next_id += 1

country_name_to_paisid = dict(zip(pais["name"], pais["PaisID"].astype(int)))
country_key_to_paisid = dict(zip(pais["_NameKey"], pais["PaisID"].astype(int)))

pais_new = pais[~pais["PaisID"].astype(int).isin(existing_pais_ids)]

# --- Arbitro ---------------------------------------------------------------

print("matches columns contain referee?:", "referee.id" in matches.columns)

if "referee.id" in matches.columns:
    arb = matches.dropna(subset=["referee.id"]).copy()
else:
    arb = pd.DataFrame(columns=["referee.id", "referee.name", "referee.country.name"])

arbitro = pd.DataFrame({
    "ArbitroID": pd.to_numeric(arb.get("referee.id"), errors="coerce"),
    "Nombre": arb.get("referee.name"),
    "PaisNombre": arb.get("referee.country.name"),
}).drop_duplicates(subset=["ArbitroID"]).dropna(subset=["ArbitroID"])

print("arbitro extracted:", len(arbitro))
if not arbitro.empty:
    print("arbitro ids (extracted):", sorted(set(arbitro["ArbitroID"].astype(int).tolist()))[:20])

arbitro_new = arbitro[~arbitro["ArbitroID"].astype(int).isin(existing_arbitro_ids)].copy()

print("arbitro new (after dedup):", len(arbitro_new))
if arbitro_new.empty and not arbitro.empty:
    overlap = sorted(set(arbitro["ArbitroID"].astype(int).tolist()) & set(existing_arbitro_ids))
    print("arbitro filtered because already existed (sample):", overlap[:20])

if not arbitro_new.empty:
    missing_ref_countries = (
        arbitro_new[["PaisNombre"]]
        .dropna(subset=["PaisNombre"])
        .drop_duplicates()
        .reset_index(drop=True)
    )

    extra_rows = []
    for _, rr in missing_ref_countries.iterrows():
        cname = rr["PaisNombre"]
        ckey = norm_pais_nombre(cname)
        if ckey in country_key_to_paisid:
            continue
        if ckey in existing_pais_by_name:
            country_key_to_paisid[ckey] = existing_pais_by_name[ckey]
            country_name_to_paisid[cname] = existing_pais_by_name[ckey]
            continue

        country_key_to_paisid[ckey] = next_id
        country_name_to_paisid[cname] = next_id
        extra_rows.append({"name": cname, "PaisID": next_id})
        next_id += 1

    if extra_rows:
        pais_new = pd.concat([pais_new, pd.DataFrame(extra_rows)], ignore_index=True)

pais_statements = [
    "INSERT INTO Pais (ContinenteID, Nombre, PaisID) VALUES "
    f"(NULL, {sql_escape(r['name'])}, {int(r['PaisID'])});"
    for _, r in pais_new.drop_duplicates(subset=["PaisID"]).iterrows()
]
write_inserts(out_dir / "insert_pais.sql", pais_statements)

arbitro_new["PaisID"] = arbitro_new["PaisNombre"].map(country_name_to_paisid)
arb_statements = [
    "INSERT INTO Arbitro (ArbitroID, Nombre, PaisID) VALUES "
    f"({int(r['ArbitroID'])}, {sql_escape(r['Nombre'])}, {('NULL' if pd.isna(r['PaisID']) else int(r['PaisID']))});"
    for _, r in arbitro_new.iterrows()
]
write_inserts(out_dir / "insert_arbitro.sql", arb_statements)


print(f"Partidos guardados: {len(matches)}")
print(f"Script guardados en: {out_dir}")

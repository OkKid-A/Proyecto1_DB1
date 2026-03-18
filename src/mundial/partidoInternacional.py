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


def write_sql(path: Path, statements: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(("\n".join(statements) + ("\n" if statements else "")), encoding="utf-8")


def parse_existing_pk(sql_path: Path, table: str) -> set[int]:
    if not sql_path.exists():
        return set()
    rx = re.compile(
        rf"INSERT\s+INTO\s+{re.escape(table)}\b.*VALUES\s*\(\s*(\d+)\s*,",
        re.IGNORECASE,
    )
    out: set[int] = set()
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if m:
            out.add(int(m.group(1)))
    return out


def parse_existing_pais_by_name(sql_path: Path) -> dict[str, int]:
    if not sql_path.exists():
        return {}
    rx = re.compile(
        r"INSERT\s+INTO\s+Pais\b.*VALUES\s*\(\s*NULL\s*,\s*'((?:''|[^'])*)'\s*,\s*(\d+)\s*\)\s*;",
        re.IGNORECASE,
    )
    out: dict[str, int] = {}
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if not m:
            continue
        out[m.group(1).replace("''", "'")] = int(m.group(2))
    return out


def parse_partido_ids_from_insert(sql_path: Path) -> set[int]:
    return parse_existing_pk(sql_path, "Partido")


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


# --- paths ------------------------------------------------------------------

base_dir = Path("/home/kida/Documents/ProyectosPython")
src_json = base_dir / "sources" / "Mundial" / "partidos" / "FIFA_W_C_2022" / "106___Matches__FWC_2022.json"

scripts_dir = base_dir / "scripts"
mundial_dir = scripts_dir / "Mundial"
out_2022 = mundial_dir / "2022"

existing_pais_by_name = {}
existing_pais_by_name |= parse_existing_pais_by_name(scripts_dir / "insert_pais.sql")
existing_pais_by_name |= parse_existing_pais_by_name(mundial_dir / "insert_pais.sql")

existing_pais_ids = set(existing_pais_by_name.values())

existing_etapa_ids = set()
existing_etapa_ids |= parse_existing_pk(scripts_dir / "insert_etapa_competicion.sql", "EtapaCompeticion")
existing_etapa_ids |= parse_existing_pk(mundial_dir / "insert_etapa_competicion.sql", "EtapaCompeticion")

existing_arbitro_ids = set()
existing_arbitro_ids |= parse_existing_pk(scripts_dir / "insert_arbitro.sql", "Arbitro")
existing_arbitro_ids |= parse_existing_pk(mundial_dir / "insert_arbitro.sql", "Arbitro")

existing_estadio_ids = set()
existing_estadio_ids |= parse_existing_pk(scripts_dir / "insert_estadio.sql", "Estadio")
existing_estadio_ids |= parse_existing_pk(mundial_dir / "insert_estadio.sql", "Estadio")

insert_partido_2022_path = mundial_dir / "insert_partido_2022.sql"
existing_partido_2022_ids = parse_partido_ids_from_insert(insert_partido_2022_path)

with src_json.open("r", encoding="utf-8") as f:
    rows = json.load(f)

matches = pd.json_normalize(rows, sep=".")

# --- Pais  -------------------------------

pais_from_ref = extract_country(matches.get("referee.country", pd.Series(dtype=object)))
pais_from_stadium = extract_country(matches.get("stadium.country", pd.Series(dtype=object)))

pais = (
    pd.concat([pais_from_ref, pais_from_stadium], ignore_index=True)
    .dropna(subset=["name"])
    .drop_duplicates(subset=["name"])
    .reset_index(drop=True)
)

pais["PaisID"] = pais["name"].map(existing_pais_by_name)
missing = pais["PaisID"].isna()
pais.loc[missing, "PaisID"] = pd.to_numeric(pais.loc[missing, "id"], errors="coerce").astype("Int64")

max_pais = max(existing_pais_ids) if existing_pais_ids else 0
if not pais["PaisID"].dropna().empty:
    max_pais = max(max_pais, int(pais["PaisID"].dropna().max()))

next_pais = max_pais + 1
for idx in pais.index[pais["PaisID"].isna()]:
    pais.at[idx, "PaisID"] = next_pais
    next_pais += 1

pais["PaisID"] = pais["PaisID"].astype(int)
country_name_to_paisid = dict(zip(pais["name"], pais["PaisID"]))

pais_new = pais[~pais["PaisID"].isin(existing_pais_ids)]
pais_2022_sql = [
    "INSERT INTO Pais (ContinenteID, Nombre, PaisID) VALUES "
    f"(NULL, {sql_escape(r['name'])}, {int(r['PaisID'])});"
    for _, r in pais_new.drop_duplicates(subset=["PaisID"]).iterrows()
]
write_sql(out_2022 / "insert_pais_2022.sql", pais_2022_sql)

# --- EtapaCompeticion -----------------------------------

etapa = pd.DataFrame(
    {
        "EtapaID": pd.to_numeric(matches.get("competition_stage.id"), errors="coerce").astype("Int64"),
        "Nombre": matches.get("competition_stage.name"),
    }
).dropna(subset=["EtapaID", "Nombre"]).drop_duplicates(subset=["EtapaID"])

etapa_new = etapa[~etapa["EtapaID"].astype(int).isin(existing_etapa_ids)]
etapa_2022_sql = [
    "INSERT INTO EtapaCompeticion (EtapaID, Nombre) VALUES "
    f"({int(r['EtapaID'])}, {sql_escape(r['Nombre'])});"
    for _, r in etapa_new.iterrows()
]
write_sql(out_2022 / "insert_etapa_competicion_2022.sql", etapa_2022_sql)

# --- Arbitro  --------------------------------------------

arb_src = matches.dropna(subset=["referee.id"]).copy()
arbitro = pd.DataFrame(
    {
        "ArbitroID": pd.to_numeric(arb_src["referee.id"], errors="coerce").astype("Int64"),
        "Nombre": arb_src.get("referee.name"),
        "PaisNombre": arb_src.get("referee.country.name"),
    }
).dropna(subset=["ArbitroID"]).drop_duplicates(subset=["ArbitroID"])

ref_countries = arbitro[["PaisNombre"]].dropna().drop_duplicates().reset_index(drop=True)
extra_pais_rows = []
for _, rr in ref_countries.iterrows():
    cname = rr["PaisNombre"]
    if cname in country_name_to_paisid:
        continue
    if cname in existing_pais_by_name:
        country_name_to_paisid[cname] = existing_pais_by_name[cname]
        continue
    country_name_to_paisid[cname] = next_pais
    extra_pais_rows.append(cname)
    next_pais += 1

if extra_pais_rows:
    extra_sql = [
        "INSERT INTO Pais (ContinenteID, Nombre, PaisID) VALUES "
        f"(NULL, {sql_escape(cname)}, {int(country_name_to_paisid[cname])});"
        for cname in extra_pais_rows
    ]
    write_sql(out_2022 / "insert_pais_2022.sql", pais_2022_sql + extra_sql)

arbitro["PaisID"] = arbitro["PaisNombre"].map(country_name_to_paisid).astype("Int64")
arbitro_new = arbitro[~arbitro["ArbitroID"].astype(int).isin(existing_arbitro_ids)]

arbitro_2022_sql = [
    "INSERT INTO Arbitro (ArbitroID, Nombre, PaisID) VALUES "
    f"({int(r['ArbitroID'])}, {sql_escape(r['Nombre'])}, {('NULL' if pd.isna(r['PaisID']) else int(r['PaisID']))});"
    for _, r in arbitro_new.iterrows()
]
write_sql(out_2022 / "insert_arbitro_2022.sql", arbitro_2022_sql)

# --- Estadio  --------------------------------------------

stad_src = matches.dropna(subset=["stadium.id"]).copy()
estadio = pd.DataFrame(
    {
        "EstadioID": pd.to_numeric(stad_src["stadium.id"], errors="coerce").astype("Int64"),
        "Nombre": stad_src.get("stadium.name"),
        "PaisNombre": stad_src.get("stadium.country.name"),
    }
).dropna(subset=["EstadioID"]).drop_duplicates(subset=["EstadioID"])

estadio["Nombre"] = estadio["Nombre"].astype(str).str.strip()
estadio["PaisID"] = estadio["PaisNombre"].map(country_name_to_paisid).astype("Int64")
estadio_new = estadio[~estadio["EstadioID"].astype(int).isin(existing_estadio_ids)]

estadio_2022_sql = [
    "INSERT INTO Estadio (EstadioID, Nombre, CIudadID, PaisID) VALUES "
    f"({int(r['EstadioID'])}, {sql_escape(r['Nombre'])}, NULL, {int(r['PaisID']) if not pd.isna(r['PaisID']) else 'NULL'});"
    for _, r in estadio_new.iterrows()
]
write_sql(out_2022 / "insert_estadio_2022.sql", estadio_2022_sql)

# --- Update Partido  --------------

def parse_partidos_2022_key(sql_path: Path) -> pd.DataFrame:
    if not sql_path.exists():
        return pd.DataFrame(columns=["PartidoID", "Fecha", "HoraInicio", "Nombre"])

    rx = re.compile(
        r"INSERT\s+INTO\s+Partido\b.*VALUES\s*\(\s*(\d+)\s*,\s*'((?:''|[^'])*)'\s*,\s*DATE\s*'(\d{4}-\d{2}-\d{2})'\s*,\s*CAST\('([^']+)'\s+AS\s+TIME\)",
        re.IGNORECASE,
    )
    out = []
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if not m:
            continue
        out.append(
            {
                "PartidoID": int(m.group(1)),
                "Nombre": m.group(2).replace("''", "'"),
                "Fecha": m.group(3),
                "HoraInicio": m.group(4),
            }
        )
    return pd.DataFrame(out)


def _norm_time_hms(s: str) -> str:
    s = str(s or "").strip()
    s = re.sub(r"\.\d+$", "", s)
    if re.fullmatch(r"\d{2}:\d{2}", s):
        s = s + ":00"
    return s


def _shift_hours(hms: str, delta: int) -> str:
    m = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})", hms)
    if not m:
        return hms
    hh, mm, ss = map(int, m.groups())
    hh = (hh + delta) % 24
    return f"{hh:02d}:{mm:02d}:{ss:02d}"


def parse_partido_2022_inserts(sql_path: Path) -> pd.DataFrame:
    if not sql_path.exists():
        return pd.DataFrame(columns=["PartidoID", "Fecha", "HoraInicio", "Nombre"])

    rx = re.compile(
        r"VALUES\s*\(\s*(\d+)\s*,\s*'((?:''|[^'])*)'\s*,\s*DATE\s*'(\d{4}-\d{2}-\d{2})'\s*,\s*CAST\('([^']+)'\s+AS\s+TIME\)",
        re.IGNORECASE,
    )
    out = []
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if not m:
            continue
        out.append(
            {
                "PartidoID": int(m.group(1)),
                "Nombre": m.group(2).replace("''", "'"),
                "Fecha": m.group(3),
                "HoraInicio": _norm_time_hms(m.group(4)),
            }
        )
    return pd.DataFrame(out)


def patch_insert_partido_2022_inplace(
    sql_path: Path,
    key_to_estadio: dict[tuple[str, str], int],
    key_to_arbitro: dict[tuple[str, str], int],
) -> None:
    """
    Patch EstadioID + ArbitroID in each INSERT line, matching by (Fecha, HoraInicio, Grupo?).
    We intentionally do NOT touch PartidoID/Nombre/EtapaID/etc.
    """
    if not sql_path.exists():
        return

    rx = re.compile(
        r"^(INSERT\s+INTO\s+Partido\b.*?VALUES\s*\(\s*)"
        r"(\d+)"  
        r"("  
        r"(?:\s*,\s*'(?:(?:'')|[^']*)'\s*,\s*DATE\s*'\d{4}-\d{2}-\d{2}'\s*,\s*CAST\('[^']+'\s+AS\s+TIME\)\s*,\s*[^,]*\s*,\s*[^,]*\s*,\s*)"
        r")"
        r"([^,]+)"  
        r"(\s*,\s*[^,]+\s*,\s*)"  
        r"([^,]+)"  
        r"(\s*,\s*(?:NULL|'(?:(?:'')|[^']*)')\s*\)\s*;)\s*$",
        re.IGNORECASE,
    )

    parsed = parse_partido_2022_inserts(sql_path)
    key_by_pid = {int(r.PartidoID): (str(r.Fecha), str(r.HoraInicio)) for r in parsed.itertuples(index=False)}

    new_lines, changed = [], 0
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.match(line)
        if not m:
            new_lines.append(line)
            continue

        pid = int(m.group(2))
        key = key_by_pid.get(pid)
        if not key:
            new_lines.append(line)
            continue

        estadio = key_to_estadio.get(key)
        arbitro = key_to_arbitro.get(key)

        if estadio is None or arbitro is None:
            k2 = (key[0], _shift_hours(key[1], +4))
            k3 = (key[0], _shift_hours(key[1], -4))
            estadio = estadio if estadio is not None else key_to_estadio.get(k2) or key_to_estadio.get(k3)
            arbitro = arbitro if arbitro is not None else key_to_arbitro.get(k2) or key_to_arbitro.get(k3)

        if estadio is None and arbitro is None:
            new_lines.append(line)
            continue

        estadio_tok = str(int(estadio)) if estadio is not None else m.group(4).strip()
        arbitro_tok = str(int(arbitro)) if arbitro is not None else m.group(6).strip()

        new_lines.append(f"{m.group(1)}{pid}{m.group(3)}{estadio_tok}{m.group(5)}{arbitro_tok}{m.group(7)}")
        changed += 1

    sql_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print(f"Patched Partido INSERT rows: {changed} -> {sql_path}")


# --- Update Partido  ---------------------

partidos_2022 = parse_partido_2022_inserts(insert_partido_2022_path)

if not partidos_2022.empty:
    mkey = pd.DataFrame(
        {
            "Fecha": matches.get("match_date").astype(str),
            "HoraInicio": matches.get("kick_off").astype(str).map(_norm_time_hms),
            "EstadioID": pd.to_numeric(matches.get("stadium.id"), errors="coerce").astype("Int64"),
            "ArbitroID": pd.to_numeric(matches.get("referee.id"), errors="coerce").astype("Int64"),
        }
    ).dropna(subset=["Fecha", "HoraInicio"])

    k = list(zip(mkey["Fecha"], mkey["HoraInicio"]))
    mkey["_k"] = k
    key_to_estadio = mkey.dropna(subset=["EstadioID"]).drop_duplicates(subset=["_k"]).set_index("_k")["EstadioID"].astype(int).to_dict()
    key_to_arbitro = mkey.dropna(subset=["ArbitroID"]).drop_duplicates(subset=["_k"]).set_index("_k")["ArbitroID"].astype(int).to_dict()

    patch_insert_partido_2022_inplace(insert_partido_2022_path, key_to_estadio, key_to_arbitro)

write_sql(out_2022 / "update_partido_estadio_arbitro_2022.sql", [])

print(f"Partidos convertidos: {len(matches)}")
print(f"PartidosEncontrados: {len(existing_partido_2022_ids)}")
print(f"Salida: {out_2022}")


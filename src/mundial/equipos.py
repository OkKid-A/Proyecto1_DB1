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

def norm_key(s: str) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)) or pd.isna(s):
        return ""
    s = str(s).replace("\ufeff", "").strip().lower()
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

base_dir = Path("/home/kida/Documents/ProyectosPython")
src_csv = base_dir / "sources" / "Mundial" / "fifa_ranking_2022-10-06.csv"

scripts_dir = base_dir / "scripts"
out_dir = scripts_dir / "Mundial"
out_dir.mkdir(parents=True, exist_ok=True)

champions_scripts_dir = scripts_dir / "Champions"
laliga_scripts_dir = scripts_dir / "LaLiga"

equipo_nombre_to_id = {}
equipo_nombre_to_id |= parse_equipo_nombre_to_id(out_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(scripts_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(champions_scripts_dir / "insert_equipo.sql")
equipo_nombre_to_id |= parse_equipo_nombre_to_id(laliga_scripts_dir / "insert_equipo.sql")

existing_einter_ids = set()
existing_einter_ids |= parse_existing_pk(out_dir / "insert_equipo_internacional.sql", "EquipoInternacional")
existing_einter_ids |= parse_existing_pk(scripts_dir / "insert_equipo_internacional.sql", "EquipoInternacional")
existing_einter_ids |= parse_existing_pk(champions_scripts_dir / "insert_equipo_internacional.sql", "EquipoInternacional")
existing_einter_ids |= parse_existing_pk(laliga_scripts_dir / "insert_equipo_internacional.sql", "EquipoInternacional")

df = pd.read_csv(src_csv, dtype=str, keep_default_na=False, na_values=[""])
df = df.replace({r"^\s*$": pd.NA}, regex=True).dropna(how="all").copy()

for c in ["team", "team_code", "association", "rank", "previous_rank", "points", "previous_points"]:
    if c in df.columns:
        df[c] = (
            df[c]
            .astype("string")
            .str.replace("\ufeff", "", regex=False)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

df["rank"] = pd.to_numeric(df["rank"], errors="coerce").astype("Int64")
df["previous_rank"] = pd.to_numeric(df["previous_rank"], errors="coerce").astype("Int64")
df["points"] = pd.to_numeric(df["points"], errors="coerce")
df["previous_points"] = pd.to_numeric(df["previous_points"], errors="coerce")

df["EquipoID"] = df["team"].map(lambda n: equipo_nombre_to_id.get(norm_key(n)))
df = df.dropna(subset=["EquipoID", "rank", "previous_rank", "points", "previous_points"]).copy()
df["EquipoID"] = df["EquipoID"].astype(int)

SNAPSHOT = "2022-10-06"
df["EquipoInterID"] = df["EquipoID"].map(lambda eid: stable_id(f"{eid}||{SNAPSHOT}", salt=900_000_001))

df_new = df[~df["EquipoInterID"].astype(int).isin(existing_einter_ids)]

statements = [
    "INSERT INTO EquipoInternacional (EquipoInterID, Rank, RankPrevio, Puntos, PuntosPrevios, EquipoID) VALUES ("
    f"{int(r['EquipoInterID'])}, {int(r['rank'])}, {int(r['previous_rank'])}, {float(r['points'])}, {float(r['previous_points'])}, {int(r['EquipoID'])}"
    ");"
    for _, r in df_new.iterrows()
]

write_inserts(out_dir / "insert_equipo_internacional.sql", statements)

print(f"Filas ranking leidas: {len(df)}")
print(f"EquipoInternacional nuevos: {len(df_new)}")
print(f"Scripts guardados en: {out_dir}")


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

def parse_existing_coordenada_rows(sql_path: Path, table: str = "Coordenada") -> set[tuple[str, str]]:
    if not sql_path.exists():
        return set()

    rx = re.compile(
        rf"INSERT\s+INTO\s+{re.escape(table)}\b.*?VALUES\s*\(\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*\)\s*;",
        re.IGNORECASE,
    )
    out: set[tuple[str, str]] = set()
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if not m:
            continue
        lat, lon = m.group(1), m.group(2)
        out.add((lat.strip(), lon.strip()))
    return out

def read_insert_coordenada_to_df(sql_path: Path, table: str = "Coordenada") -> pd.DataFrame:
    if not sql_path.exists():
        return pd.DataFrame(columns=["Latitud", "Longitud"])

    rx = re.compile(
        rf"INSERT\s+INTO\s+{re.escape(table)}\b.*?VALUES\s*\(\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*\)\s*;",
        re.IGNORECASE,
    )

    rows: list[dict] = []
    for line in sql_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = rx.search(line)
        if not m:
            continue
        rows.append({"Latitud": m.group(1), "Longitud": m.group(2)})

    if not rows:
        return pd.DataFrame(columns=["Latitud", "Longitud"])

    df = pd.DataFrame(rows)
    df["Latitud"] = pd.to_numeric(df["Latitud"], errors="coerce")
    df["Longitud"] = pd.to_numeric(df["Longitud"], errors="coerce")
    return df.dropna(subset=["Latitud", "Longitud"]).reset_index(drop=True)

def coord_key(lat: float, lon: float) -> tuple[str, str]:
    return (f"{float(lat):.8f}", f"{float(lon):.8f}")

# --- Coordenada  -------------------

base_dir = Path("/home/kida/Documents/ProyectosPython")

src_insert = base_dir / "scripts" / "Champions" / "insert_coordenada.sql"

out_dir = base_dir / "scripts" / "Champions" / "coord"
out_dir.mkdir(parents=True, exist_ok=True)
dst_insert = out_dir / "insert_coordenada.sql"

existing_coordenada_ids = parse_existing_pk(dst_insert, "Coordenada")

rx_coord_id = re.compile(
    r"INSERT\s+INTO\s+Coordenada\b.*?VALUES\s*\(\s*(\d+)\s*,",
    re.IGNORECASE,
)

src_lines = []
if src_insert.exists():
    src_lines = src_insert.read_text(encoding="utf-8", errors="ignore").splitlines()

rows = []
for line in src_lines:
    m = rx_coord_id.search(line)
    if not m:
        continue
    rows.append({"CoordenadaID": int(m.group(1)), "line": line})

df = pd.DataFrame(rows, columns=["CoordenadaID", "line"])

if df.empty:
    coord_statements: list[str] = []
else:
    df = df.drop_duplicates(subset=["CoordenadaID"], keep="first").copy()
    df_new = df[~df["CoordenadaID"].isin(existing_coordenada_ids)]
    coord_statements = df_new["line"].tolist()

write_inserts(dst_insert, coord_statements)

print(f"Coordenadas leidas (src): {len(df)}")
print(f"Coordenadas nuevas (dst): {len(coord_statements)}")
print(f"Script guardados en: {dst_insert}")

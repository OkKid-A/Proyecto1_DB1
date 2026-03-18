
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
    if v is None or v is pd.NA or (isinstance(v, float) and pd.isna(v)) or pd.isna(v):
        return "NULL"
    return "TRUE" if bool(v) else "FALSE"

def date_sql(v) -> str:
    return "NULL" if v is None or (isinstance(v, float) and pd.isna(v)) else f"DATE {sql_escape(v)}"

def time_sql(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"

    if isinstance(v, (int, float)) and not pd.isna(v):
        secs = int(round(float(v)))
        h = secs // 3600
        m = (secs % 3600) // 60
        s = secs % 60
        s_str = f"{h:02d}:{m:02d}:{s:02d}"
        return f"CAST({sql_escape(s_str)} AS TIME)"

    s = str(v).strip()

    if s.isdigit():
        secs = int(s)
        h = secs // 3600
        m = (secs % 3600) // 60
        sec = secs % 60
        s_str = f"{h:02d}:{m:02d}:{sec:02d}"
        return f"CAST({sql_escape(s_str)} AS TIME)"

    if "." in s:
        s = s.split(".", 1)[0]

    m_match = re.fullmatch(r"(\d+):(\d{2})$", s)
    if m_match:
        minutes = int(m_match.group(1))
        seconds = int(m_match.group(2))
        total_secs = minutes * 60 + seconds
        h = total_secs // 3600
        m2 = (total_secs % 3600) // 60
        s2 = total_secs % 60
        s_str = f"{h:02d}:{m2:02d}:{s2:02d}"
        return f"CAST({sql_escape(s_str)} AS TIME)"

    return f"CAST({sql_escape(s)} AS TIME)"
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

def parse_existing_jugador_ids(sql_path: Path) -> dict[int, int]:
    if not sql_path.exists():
        return {}
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    out: dict[int, int] = {}
    rx = re.compile(r"INSERT\s+INTO\s+Jugador\b.*VALUES\s*\(.*,\s*(\d+)\s*\)\s*;", re.IGNORECASE)
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        jid = int(m.group(1))
        out[jid] = jid
    return out

def parse_existing_event_ids(sql_path: Path) -> int:
    if not sql_path.exists():
        return 0
    txt = sql_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    rx = re.compile(r"INSERT\s+INTO\s+Evento\b.*VALUES\s*\(\s*(\d+)\s*,", re.IGNORECASE)
    max_id = 0
    for line in txt:
        m = rx.search(line)
        if not m:
            continue
        try:
            v = int(m.group(1))
        except Exception:
            continue
        if v > max_id:
            max_id = v
    return max_id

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

def isin_int(s: pd.Series, existing_ids: set[int]) -> pd.Series:
    if s is None:
        return pd.Series(False)
    s2 = pd.to_numeric(s, errors="coerce").astype("Int64")
    return s2.notna() & s2.isin(list(existing_ids))

def _seconds_to_hhmmss(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    h = total_seconds // 3600
    m = (total_seconds % 3600) // 60
    s = total_seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def _normalize_time_literal(s: str) -> str:
    s = str(s).strip()
    if s.isdigit():
        return _seconds_to_hhmmss(int(s))
    if "." in s:
        s = s.split(".", 1)[0]

    m_ms = re.fullmatch(r"(\d+):(\d{2})$", s)
    if m_ms:
        minutes = int(m_ms.group(1))
        seconds = int(m_ms.group(2))
        return _seconds_to_hhmmss(minutes * 60 + seconds)

    m_hms = re.fullmatch(r"(\d{1,3}):(\d{1,2}):(\d{1,2})$", s)
    if m_hms:
        h, m, sec = (int(m_hms.group(1)), int(m_hms.group(2)), int(m_hms.group(3)))
        return f"{h:02d}:{m:02d}:{sec:02d}"

    return s

def fix_cast_time_expr(expr: str) -> str:
    """
    Fix CAST('<value>' AS TIME) where <value> might be seconds ("1") or MM:SS ("90:00").
    Returns original expr if it doesn't match.
    """
    rx = re.compile(r"CAST\s*\(\s*'([^']*)'\s+AS\s+TIME\s*\)", re.IGNORECASE)
    m = rx.fullmatch(expr.strip())
    if not m:
        return expr
    inner = m.group(1)
    fixed = _normalize_time_literal(inner)
    return f"CAST('{fixed}' AS TIME)"

def _split_sql_values(values_blob: str) -> list[str]:
    """
    Split VALUES(...) content into tokens, respecting quotes and nested parens (CAST(...)).
    Minimal SQL splitter good enough for this file's INSERTs.
    """
    out, buf = [], []
    depth = 0
    in_str = False
    i = 0
    while i < len(values_blob):
        ch = values_blob[i]
        if in_str:
            buf.append(ch)
            if ch == "'":
                if i + 1 < len(values_blob) and values_blob[i + 1] == "'":
                    buf.append(values_blob[i + 1])
                    i += 1
                else:
                    in_str = False
        else:
            if ch == "'":
                in_str = True
                buf.append(ch)
            elif ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                out.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        i += 1
    if buf:
        out.append("".join(buf).strip())
    return out

base_dir = Path("/home/kida/Documents/ProyectosPython")

in_sql = base_dir / "scripts" / "Champions" / "insert_evento.sql"

dups_dir = base_dir / "scripts" / "Champions" / "dups"
dups_dir.mkdir(parents=True, exist_ok=True)
out_sql = dups_dir / "insert_evento.sql"
out_sql_pref = dups_dir / "insert_evento_1prefix.sql"

if not in_sql.exists():
    raise SystemExit(f"No se encontró: {in_sql}")

lines = in_sql.read_text(encoding="utf-8", errors="ignore").splitlines()

insert_rx = re.compile(
    r"^\s*INSERT\s+INTO\s+Evento\s*\(([^)]*)\)\s*VALUES\s*\((.*)\)\s*;\s*$",
    re.IGNORECASE,
)

out_lines: list[str] = []
fixed_count = 0
seen_inserts = 0
prefixed_id_count = 0
out_lines_pref: list[str] = []
prefix_start = 14598

for line in lines:
    m = insert_rx.match(line)
    if not m:
        out_lines.append(line)
        continue

    seen_inserts += 1
    cols_blob = m.group(1)
    vals_blob = m.group(2)

    cols = [c.strip().strip('"') for c in cols_blob.split(",")]
    vals = _split_sql_values(vals_blob)

    if len(cols) != len(vals):
        out_lines.append(line)
        continue

    try:
        dur_idx = cols.index("Duracion")
    except ValueError:
        out_lines.append(line)
        continue

    before = vals[dur_idx]
    after = fix_cast_time_expr(before)
    if after != before:
        vals[dur_idx] = after
        fixed_count += 1

    rebuilt = f"INSERT INTO Evento ({', '.join(cols)}) VALUES ({', '.join(vals)});"
    out_lines.append(rebuilt)

    try:
        evt_idx = cols.index("EventoID")
    except ValueError:
        evt_idx = 0

    vals_pref = list(vals)
    prefixed_this = False
    if seen_inserts >= prefix_start:
        orig = vals_pref[evt_idx].strip()
        m_plain = re.fullmatch(r"(\d+)", orig)
        m_quoted = re.fullmatch(r"'?(\d+)'?", orig)
        if m_plain:
            vals_pref[evt_idx] = "1" + m_plain.group(1)
            prefixed_id_count += 1
            prefixed_this = True
        elif m_quoted:
            quote = "'" if orig.startswith("'") and orig.endswith("'") else ""
            vals_pref[evt_idx] = quote + ("1" + m_quoted.group(1)) + quote
            prefixed_id_count += 1
            prefixed_this = True

    rebuilt_pref = f"INSERT INTO Evento ({', '.join(cols)}) VALUES ({', '.join(vals_pref)});"
    if prefixed_this and (vals_pref[evt_idx] != vals[evt_idx]):
        out_lines_pref.append(rebuilt_pref)

out_sql.write_text("\n".join(out_lines) + ("\n" if out_lines else ""), encoding="utf-8")
out_sql_pref.write_text("\n".join(out_lines_pref) + ("\n" if out_lines_pref else ""), encoding="utf-8")

print(f"Evento INSERTs leídos: {seen_inserts}")
print(f"Duracion CAST(...) corregidos: {fixed_count}")
print(f"Salida: {out_sql}")
print(f"Salida con EventoID prefijados '1': {out_sql_pref}")
print(f"Evento IDs prefijados: {prefixed_id_count}")

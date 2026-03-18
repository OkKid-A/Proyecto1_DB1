import re
from pathlib import Path

import pandas as pd

base_dir = Path("/home/kida/Documents/ProyectosPython")

scripts_champions = base_dir / "scripts" / "Champions"
asignacion_path = scripts_champions / "insert_asignacion_alineacion.sql"

def _read_lines(p: Path) -> list[str]:
    if not p.exists():
        return []
    return p.read_text(encoding="utf-8", errors="ignore").splitlines()

def _write_lines(path: Path, lines: list[str]) -> None:
    path.write_text(("\n".join(lines) + ("\n" if lines else "")), encoding="utf-8")

def _split_values(raw: str) -> list[str]:
    out, buf, in_str, par = [], [], False, 0
    i = 0
    while i < len(raw):
        c = raw[i]
        if c == "'" and (i == 0 or raw[i - 1] != "\\"):
            in_str = not in_str
            buf.append(c)
        elif not in_str and c == "(":
            par += 1
            buf.append(c)
        elif not in_str and c == ")":
            par = max(0, par - 1)
            buf.append(c)
        elif not in_str and par == 0 and c == ",":
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(c)
        i += 1
    if buf:
        out.append("".join(buf).strip())
    return out

# --- Parse AsignacionAlineacion ----------------------------------------------
rx_aa = re.compile(
    r"^\s*INSERT\s+INTO\s+AsignacionAlineacion\s*\([^)]*\)\s*VALUES\s*\((?P<vals>.*)\)\s*;\s*$",
    re.IGNORECASE,
)

src_lines = _read_lines(asignacion_path)

aa_rows = []
passthrough: list[tuple[int, str]] = []
for i, line in enumerate(src_lines):
    m = rx_aa.match(line)
    if not m:
        passthrough.append((i, line))
        continue
    vals = _split_values(m.group("vals").strip())
    aa_rows.append(
        {
            "src_i": i,
            "vals": vals,
            "AsignacionID": int(vals[0]),
            "AlineacionID": int(vals[1]),
            "PeriodoInicio": int(vals[4]),
            "HoraInicio": vals[2],
        }
    )

aa = pd.DataFrame(aa_rows)

if aa.empty:
    print("No AsignacionAlineacion encontrados ")
else:
    aa_sorted = aa.sort_values(["AlineacionID", "PeriodoInicio", "HoraInicio", "src_i"], kind="stable").copy()

    def _suffix_id(base_id: int, occ: int) -> int:
        return base_id if occ == 0 else int(f"{base_id}{occ}")

    seen: set[int] = set()
    occ_by_base: dict[int, int] = {}
    new_ids: list[int] = []
    renamed = 0

    for base in aa_sorted["AsignacionID"].astype(int).tolist():
        occ = occ_by_base.get(base, 0)
        candidate = _suffix_id(base, occ)
        while candidate in seen:
            occ += 1
            candidate = _suffix_id(base, occ)
        if candidate != base:
            renamed += 1
        occ_by_base[base] = occ + 1
        seen.add(candidate)
        new_ids.append(candidate)

    aa_sorted["AsignacionID_new"] = new_ids

    time_rx = re.compile(r"CAST\(\s*'([^']+)'\s+AS\s+TIME\s*\)", re.IGNORECASE)

    def _normalize_time_token(tok: str) -> str:
        m = time_rx.search(tok)
        if not m:
            return tok
        s = m.group(1)
        parts = s.split(":")
        try:
            if len(parts) == 3:
                h = int(parts[0])
                mm = int(parts[1])
                ss = int(parts[2])
            elif len(parts) == 2:
                mins = int(parts[0])
                ss = int(parts[1])
                total_seconds = mins * 60 + ss
                h = total_seconds // 3600
                mm = (total_seconds % 3600) // 60
                ss = total_seconds % 60
            else:
                return tok
            normalized = f"{h:02d}:{mm:02d}:{ss:02d}"
            return f"CAST('{normalized}' AS TIME)"
        except Exception:
            return tok

    def _rewrite_aa_line(vals: list[str], new_asig_id: int) -> str:
        vals2 = vals.copy()
        vals2 = [_normalize_time_token(v) for v in vals2]
        vals2[0] = str(new_asig_id)
        return (
            "INSERT INTO AsignacionAlineacion (AsignacionID, AlineacionID, HoraInicio, HoraFin, PeriodoInicio, PeriodoFin, "
            "RazonFinal, NuevaPosicionID, RazonInicio) VALUES "
            f"({', '.join(vals2)});"
        )

    rewritten_by_i = {
        int(r["src_i"]): _rewrite_aa_line(r["vals"], int(r["AsignacionID_new"]))
        for _, r in aa_sorted.iterrows()
    }

    out_lines = []
    for i, line in enumerate(src_lines):
        out_lines.append(rewritten_by_i.get(i, line))
    _write_lines(asignacion_path, out_lines)

    dup_rows = int(aa["AsignacionID"].duplicated(keep=False).sum())
    distinct_dups = int(aa["AsignacionID"].value_counts().gt(1).sum())
    print(f"AsignacionAlineacion inserts (parsed): {len(aa)}")
    print(f"Duplicated AsignacionID rows (pre-fix): {dup_rows} across {distinct_dups} IDs")
    print(f"Rows renamed (AsignacionID changed): {renamed}")
    print(f"Total lines in/out: {len(src_lines)} -> {len(out_lines)} (non-matching lines preserved)")
    print(f"Rewrote: {asignacion_path}")

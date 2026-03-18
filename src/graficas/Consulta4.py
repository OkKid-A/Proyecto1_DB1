import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta.csv",
    base_dir / ".." / "public" / "Consulta4.csv",
    Path.cwd() / "public" / "Consulta4.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta5.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

required = ["TEMPORADA", "COMPETICION", "ETAPA", "EQUIPOLOCAL", "EQUIPOVISITANTE", "MAXGOLESTOTAL"]
missing = [c for c in required if c not in df.columns]
if missing:
    raise SystemExit(f"Missing columns: {missing}. Available: {list(df.columns)}")

df["MatchLabel"] = df["TEMPORADA"].astype(str) + " - " + df["EQUIPOLOCAL"] + " vs " + df["EQUIPOVISITANTE"]

df = df.sort_values("MAXGOLESTOTAL", ascending=False)

plt.figure(figsize=(12, 6))
plt.barh(df["MatchLabel"], df["MAXGOLESTOTAL"], color="steelblue")
plt.xlabel("Goles Totales")
plt.title("Top 10 Finales con la Mayor Cantidad de Goles (Mundial Y Champions League)")
plt.gca().invert_yaxis()
plt.tight_layout()
plt.show()

import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta2.csv",
    base_dir / ".." / "public" / "Consulta2.csv",
    Path.cwd() / "public" / "Consulta2.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta2.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

required = ["COMPETICIONID", "NOMBREEQUIPO", "GANADOSVISITANTE", "COMPETICIONNOMBRE"]
missing = [c for c in required if c not in df.columns]
if missing:
    raise SystemExit(f"Missing columns: {missing}. Available: {list(df.columns)}")

plt.figure(figsize=(14, 6))
competitions = sorted(df["COMPETICIONID"].unique())
colors = ["steelblue", "orange", "green", "red", "purple"]

for i, comp_id in enumerate(competitions):
    subset = df[df["COMPETICIONID"] == comp_id].sort_values("GANADOSVISITANTE", ascending=False).head(5)
    plt.subplot(1, len(competitions), i + 1)
    plt.barh(subset["NOMBREEQUIPO"], subset["GANADOSVISITANTE"], color=colors[:len(subset)])
    comp_name = subset["COMPETICIONNOMBRE"].iloc[0]
    plt.title(f"Competición {comp_name}")
    plt.xlabel("Ganados Visitante")
    plt.gca().invert_yaxis()

plt.suptitle("Top 5 Equipos con Más Victorias de Visitante por Competición", fontsize=14)
plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.show()

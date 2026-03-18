import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta6.csv",
    base_dir / ".." / "public" / "Consulta6.csv",
    Path.cwd() / "public" / "Consulta6.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta6.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8", header=None, names=["TEMPORADA", "COACHNOMBRE", "TOTALPUNTOS"])
df["TOTALPUNTOS"] = pd.to_numeric(df["TOTALPUNTOS"], errors="coerce")

df["TEMPORADA_START"] = pd.to_numeric(
    df["TEMPORADA"].astype(str).str.extract(r"(\d{4})", expand=False),
    errors="coerce",
)

df = df.dropna(subset=["TEMPORADA_START", "TOTALPUNTOS"]).copy()
df["TEMPORADA_START"] = df["TEMPORADA_START"].astype(int)
df = df.sort_values(["TEMPORADA_START", "TOTALPUNTOS"], ascending=[True, False])

plt.figure(figsize=(12, 6))

for coach, g in df.groupby("COACHNOMBRE", sort=False):
    plt.scatter(g["TEMPORADA_START"], g["TOTALPUNTOS"], label=coach, s=70)

plt.title("Total Puntos por Temporada (2010–2019)")
plt.xlabel("Temporada (año inicial)")
plt.ylabel("Total Puntos")
plt.xticks(range(2010, 2020), rotation=0)
plt.grid(axis="y", alpha=0.25)

plt.legend(title="Coach", loc="best", fontsize=9)

plt.tight_layout()
plt.show()
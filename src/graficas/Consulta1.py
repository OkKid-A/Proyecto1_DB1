import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta1.csv",
    base_dir / ".." / "public" / "Consulta1.csv",
    Path.cwd() / "public" / "Consulta1.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError(
        "Consulta1.csv no encontrado: "
        + ", ".join(str(p) for p in candidates)
    )

df = pd.read_csv(csv_path, encoding="utf-8")

required = ["EQUIPO", "NOMBREEQUIPO", "TOTALGOLES", "TOTALCHAMPIONS"]
missing = [c for c in required if c not in df.columns]
if missing:
    raise SystemExit(f"No tiene las columnas correctas {csv_path}: {missing}. Available: {list(df.columns)}")

top10 = df.sort_values("TOTALGOLES", ascending=False).head(10)

plt.figure(figsize=(10,6))
bar_width = 0.4
x = range(len(top10))

plt.bar(x, top10["TOTALGOLES"], width=bar_width, label="Total Goles", color="steelblue")
plt.bar([i + bar_width for i in x], top10["TOTALCHAMPIONS"], width=bar_width, label="Champions Goles", color="orange")

plt.xticks([i + bar_width/2 for i in x], top10["NOMBREEQUIPO"], rotation=45, ha="right")
plt.ylabel("Goals")
plt.title("Top 10 Equipos Con Más Goles en (2010–2019)")
plt.legend()
plt.tight_layout()
plt.show()

import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta5.csv",
    base_dir / ".." / "public" / "Consulta5.csv",
    Path.cwd() / "public" / "Consulta5.csv",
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

plt.figure(figsize=(10, 6))
colors = {"Champions League": "steelblue", "FIFA World Cup": "orange"}

for comp in df["COMPETICION"].unique():
    subset = df[df["COMPETICION"] == comp]
    plt.bar(subset["EQUIPO"], subset["PROMEDIOGOLESEQUIPO"],
            label=comp, color=colors[comp])

plt.ylabel("Promedio de Goles por Equipo")
plt.title("Equipos por Encima del Promedio de la Liga")
plt.xticks(rotation=45, ha="right")
plt.legend()
plt.tight_layout()
plt.show()

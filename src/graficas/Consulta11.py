import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta11.csv",
    base_dir / ".." / "public" / "Consulta11.csv",
    Path.cwd() / "public" / "Consulta11.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta11.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

df["FECHA"] = pd.to_datetime(df["FECHA"])

plt.figure(figsize=(14, 7))

plt.plot(df["FECHA"], df["POSESION"], marker="o", label="Posesión (%)")

plt.plot(df["FECHA"], df["TIROS"], marker="s", label="Tiros")

plt.plot(df["FECHA"], df["GOLES"], marker="^", label="Goles")

plt.title(f"Evolución de estadísticas - Argentina - Mundial 2022", fontsize=16)
plt.xlabel("Fecha")
plt.ylabel("Valor")
plt.legend()
plt.grid(True, linestyle="--", alpha=0.6)
plt.tight_layout()
plt.show()

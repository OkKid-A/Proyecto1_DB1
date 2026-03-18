import seaborn as sns
from mplsoccer import Pitch
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta14.csv",
    base_dir / ".." / "public" / "Consulta14.csv",
    Path.cwd() / "public" / "Consulta14.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta14.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

df["EJEX"] = df["EJEX"].astype(float)
df["EJEY"] = df["EJEY"].astype(float)

pitch = Pitch(pitch_type="statsbomb", pitch_color="#22312b", line_color="white")
fig, ax = pitch.draw(figsize=(14, 7))

sns.kdeplot(
    x=df["EJEX"], y=df["EJEY"],
    shade=True, shade_lowest=False,
    alpha=0.6, n_levels=50, cmap="Reds", ax=ax
)

pitch.scatter(df["EJEX"], df["EJEY"], ax=ax, s=10, color="yellow", alpha=0.5)

ax.set_title(f"Mapa de calor de movimientos - {df['NOMBRE'].iloc[0]}",
             fontsize=18, color="white", pad=15)
plt.show()

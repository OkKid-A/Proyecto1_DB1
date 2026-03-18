import pandas as pd
import matplotlib.pyplot as plt
from mplsoccer import Pitch
from pathlib import Path

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta10.csv",
    base_dir / ".." / "public" / "Consulta10.csv",
    Path.cwd() / "public" / "Consulta10.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta10.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

for c in ["INICIOX", "INICIOY", "FINX", "FINY"]:
    df[c] = df[c].astype(float)

pitch = Pitch(pitch_type="statsbomb", pitch_color="#22312b", line_color="white")
fig, ax = pitch.draw(figsize=(14, 7))

pitch.arrows(
    df["INICIOX"], df["INICIOY"], df["FINX"], df["FINY"],
    ax=ax, width=2, headwidth=4, headlength=4,
    color="gold", alpha=0.9
)

pitch.scatter(df["INICIOX"], df["INICIOY"], ax=ax, s=18, color="lime", alpha=0.9)

ax.set_title("Mapa de tiros que terminaron en gol (Copa del Mundo)", fontsize=18, color="white", pad=15)
plt.show()

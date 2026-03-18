import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

import seaborn as sns
import numpy as np

try:
    base_dir = Path(__file__).resolve().parent
except NameError:
    base_dir = Path.cwd()

project_root = base_dir.parents[1] if len(base_dir.parents) >= 2 else base_dir

candidates = [
    project_root / "public" / "Consulta9.csv",
    base_dir / ".." / "public" / "Consulta9.csv",
    Path.cwd() / "public" / "Consulta9.csv",
]

csv_path = None
for p in candidates:
    p = p.expanduser().resolve()
    if p.exists():
        csv_path = p
        break

if csv_path is None:
    raise FileNotFoundError("Consulta9.csv no encontrado.")

df = pd.read_csv(csv_path, encoding="utf-8")

df.columns = df.columns.str.strip()
required = {"POSESIONPERDEDOR", "POSESIONREMONTADA", "TIROSPERDEDOR", "TIROSREMONTADA",
            "GOLESPERDEDOR", "GOLESREMONTADA", "EQUIPOPERDEDOR", "EQUIPOREMONTADA",
            "IDEQUIPOREMONTADA", "DIFERENCIAGOLES"}
missing = required - set(df.columns)
if missing:
    raise SystemExit(f"Missing required columns in {csv_path}: {sorted(missing)}")

pivot = df.pivot_table(
    index="DIFERENCIAGOLES",
    columns="EQUIPOREMONTADA",
    values="POSESIONREMONTADA",
    aggfunc="mean",
)

pivot = pivot.sort_index(ascending=True)

if "POSICIONREMONTADA" in df.columns:
    col_order_series = (
        df.dropna(subset=["POSICION"])
          .groupby("EQUIPOREMONTADA")["POSICION"]
          .min()
          .sort_values()
    )
    column_order = list(col_order_series.index)
elif "IDEQUIPOREMONTADA" in df.columns and pd.api.types.is_numeric_dtype(df["IDEQUIPOREMONTADA"]):
    col_order_series = (
        df.drop_duplicates(subset=["EQUIPOREMONTADA"])
          .set_index("EQUIPOREMONTADA")["IDEQUIPOREMONTADA"]
          .astype(float)
          .sort_values()
    )
    column_order = list(col_order_series.index)
else:
    col_order_series = df.groupby("EQUIPOREMONTADA")["POSESIONREMONTADA"].mean().sort_values(ascending=False)
    column_order = list(col_order_series.index)

column_order = [c for c in column_order if c in pivot.columns]

remaining = [c for c in pivot.columns if c not in column_order]
if remaining:
    column_order.extend(sorted(remaining))  # or keep pivot.columns order by using list(pivot.columns)

pivot = pivot.reindex(columns=column_order)

def _fmt_cell(v):
    if pd.isna(v):
        return ""
    try:
        f = float(v)
    except Exception:
        return str(v)
    if np.isclose(f, round(f)):
        return str(int(round(f)))
    return f"{f:.1f}"

annot = pivot.copy().astype(object)
for r in annot.index:
    for c in annot.columns:
        annot.at[r, c] = _fmt_cell(pivot.at[r, c])

plt.figure(figsize=(10, 6))
sns.heatmap(pivot, annot=annot.values, fmt="", cmap="Reds", cbar_kws={"label": "Posesión (%)"},
            xticklabels=True, yticklabels=True)

plt.title("Mapa de calor de posesión en remontadas (una temporada)")
plt.xlabel("Equipo Remontada")
plt.ylabel("Diferencia de goles")
plt.tight_layout()
plt.show()
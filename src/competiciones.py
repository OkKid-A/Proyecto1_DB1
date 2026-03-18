import pandas as pd
from pathlib import Path

print("cwd:", Path.cwd())

df = pd.read_json("sources/competitions.json")

competitions = df[[
    "competition_id",
    "competition_name",
    "competition_gender",
    "competition_youth",
    "competition_international",
    "country_name"
]].drop_duplicates(subset=["competition_id"]).reset_index(drop=True)

seasons = df[[
    "season_id",
    "competition_id",
    "season_name"
]].drop_duplicates(subset=["season_id"]).reset_index(drop=True)

gender_to_genero_id = {
    "male": 1,
    "female": 2,
}

def sql_escape(s: str) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return "NULL"
    return "'" + str(s).replace("'", "''") + "'"

def bool_sql(b) -> str:
    return "TRUE" if bool(b) else "FALSE"

out_dir = Path("scripts")
file_comp = out_dir / "insert_competicion.sql"
file_seas = out_dir / "insert_temporada.sql"
file_pais = out_dir / "insert_pais.sql"

countries = competitions["country_name"].dropna().unique().tolist()

pais_values = []
country_to_pais_id = {}
start_id = 1
for i, country in enumerate(sorted(countries), start=start_id):
    pid = int(i)
    nombre_sql = sql_escape(country)
    continente_sql = "NULL"
    pais_values.append(f"({continente_sql}, {nombre_sql}, {pid})")
    country_to_pais_id[country] = pid

if pais_values:
    pais_statements = []
    for i, country in enumerate(sorted(countries), start=start_id):
        pid = int(i)
        nombre_sql = sql_escape(country)
        continente_sql = "NULL"
        stmt = f"INSERT INTO Pais (ContinenteID, Nombre, PaisID) VALUES ({continente_sql}, {nombre_sql}, {pid});"
        pais_statements.append(stmt)
    file_pais.write_text("\n".join(pais_statements) + "\n")
else:
    file_pais.write_text("")

values_comp = []
for _, row in competitions.iterrows():
    cid = int(row["competition_id"])
    nombre = sql_escape(row["competition_name"])
    es_juvenil = bool_sql(row["competition_youth"])
    es_internacional = bool_sql(row["competition_international"])
    genero = gender_to_genero_id.get(str(row["competition_gender"]).lower(), 0)
    country = row.get("country_name", None)
    pais = country_to_pais_id.get(country, None)
    pais_sql = str(pais) if pais is not None else "NULL"

    values_comp.append((cid, es_juvenil, es_internacional, nombre, genero, pais_sql))

if values_comp:
    comp_statements = [
        "INSERT INTO Competicion (CompeticionID, EsJuvenil, EsInternacional, Nombre, GeneroJugID, PaisID) VALUES "
        f"({cid}, {es_juvenil}, {es_internacional}, {nombre}, {genero}, {pais_sql});"
        for (cid, es_juvenil, es_internacional, nombre, genero, pais_sql) in values_comp
    ]
    file_comp.write_text("\n".join(comp_statements) + "\n")
else:
    file_comp.write_text("")

values_seas = []
for _, row in seasons.iterrows():
    tid = int(row["season_id"])
    compid = int(row["competition_id"])
    nombre = sql_escape(row["season_name"])

    values_seas.append((tid, compid, nombre))

if values_seas:
    seas_statements = [
        "INSERT INTO Temporada (TemporadaID, CompeticionID, Nombre) VALUES "
        f"({tid}, {compid}, {nombre});"
        for (tid, compid, nombre) in values_seas
    ]
    file_seas.write_text("\n".join(seas_statements) + "\n")
else:
    file_seas.write_text("")

print(f"Insert de paises escrito a {file_pais} ({len(pais_values)} filas)")
print(f"Insert de competiciones escrito a {file_comp} ({len(values_comp)} filas)")
print(f"Insert de temporadas escrito a {file_seas} ({len(values_seas)} filas)")

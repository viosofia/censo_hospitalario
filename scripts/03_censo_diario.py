# ==========================================================
# 03_censo_diario.py
# Paso 3: Calcular el censo diario (cabecera + detalle)
# ==========================================================

import pandas as pd
import numpy as np

print("Leyendo movimientos por día...")
df = pd.read_parquet("outputs/movimientos_por_dia.parquet")

print(f"Filas cargadas: {df.shape[0]:,}")

# Asegurar tipos de fecha
df["fecha_censo"] = pd.to_datetime(df["fecha_censo"])
df["INGRESO_CAMA"] = pd.to_datetime(df["INGRESO_CAMA"])
df["GIRO_CAMA"] = pd.to_datetime(df["GIRO_CAMA"])

# --------------------------------------------------
# 1) ORDENAR Y PREPARAR CLAVES
# --------------------------------------------------

df = (
    df
    .sort_values(["ID_Admmi", "INGRESO_CAMA", "Sector"])
    .reset_index(drop=True)
)

# Fecha "real" de movimiento (la que usaremos para el censo)
df["fecha_movimiento"] = df["INGRESO_CAMA"].dt.date

# --------------------------------------------------
# 2) DETECTAR PASES A NIVEL GLOBAL POR PACIENTE
# --------------------------------------------------

df_global = (
    df
    .sort_values(["ID_Admmi", "INGRESO_CAMA"])
    .reset_index(drop=True)
)

df_global["Sector_global_anterior"] = (
    df_global.groupby("ID_Admmi")["Sector"].shift(1)
)

df_global["Sector_global_siguiente"] = (
    df_global.groupby("ID_Admmi")["Sector"].shift(-1)
)

# Traemos esa info de vuelta al dataframe principal
df = df.merge(
    df_global[[
        "ID_Admmi",
        "Sector",
        "INGRESO_CAMA",
        "Sector_global_anterior",
        "Sector_global_siguiente",
    ]],
    on=["ID_Admmi", "Sector", "INGRESO_CAMA"],
    how="left",
)

# --------------------------------------------------
# 3) CONSOLIDAR CAMBIOS DE CAMA
# (1 fila por paciente / servicio / día)
# --------------------------------------------------

df["tiene_salida_hoy"] = (
    df["GIRO_CAMA"].dt.date == df["fecha_censo"].dt.date
).astype(int)

df = (
    df
    .sort_values([
        "ID_Admmi",
        "Sector",
        "fecha_censo",
        "tiene_salida_hoy",
        "GIRO_CAMA",
        "INGRESO_CAMA",
    ],
    ascending=[True, True, True, True, False, False])
    .drop_duplicates(
        subset=["ID_Admmi", "Sector", "fecha_movimiento"],
        keep="last",
    )
)

df = df.sort_values(["ID_Admmi", "INGRESO_CAMA"]).reset_index(drop=True)

# --------------------------------------------------
# 4) SECTOR ANTERIOR Y SIGUIENTE (PARA PASES)
# --------------------------------------------------

df["Sector_anterior"] = df["Sector_global_anterior"].where(
    (df["Sector_global_anterior"].notna()) &
    (df["Sector_global_anterior"] != df["Sector"])
)

df["Sector_siguiente"] = df["Sector_global_siguiente"].where(
    (df["Sector_global_siguiente"].notna()) &
    (df["Sector_global_siguiente"] != df["Sector"])
)

# --------------------------------------------------
# 5) IDENTIFICAR PRIMER SERVICIO DEL DÍA POR PACIENTE
# --------------------------------------------------

primer_servicio = (
    df
    .sort_values(["ID_Admmi", "fecha_movimiento", "INGRESO_CAMA"])
    .groupby(["ID_Admmi", "fecha_movimiento"], as_index=False)
    .first()[["ID_Admmi", "fecha_movimiento", "Sector"]]
    .rename(columns={"Sector": "primer_sector_del_dia"})
)

df = df.merge(
    primer_servicio,
    on=["ID_Admmi", "fecha_movimiento"],
    how="left",
)

df["es_primer_servicio"] = (
    df["Sector"] == df["primer_sector_del_dia"]
)

# --------------------------------------------------
# 6) FLAGS DEL CENSO (LO MÁS IMPORTANTE)
# --------------------------------------------------

# Existencia a 0hs
df["flag_exist_0hs"] = (
    (df["INGRESO_CAMA"] < df["fecha_censo"]) &
    (
        (df["GIRO_CAMA"] >= df["fecha_censo"]) |
        (df["GIRO_CAMA"].isna())
    )
)

# Existencia a 24hs
df["flag_exist_24hs"] = (
    (df["INGRESO_CAMA"] <= df["fecha_censo"]) &
    (
        (df["GIRO_CAMA"] > df["fecha_censo"]) |
        (df["GIRO_CAMA"].isna())
    )
)

# ======= NUEVA DEFINICIÓN CORRECTA DE INGRESO =======

# Primer movimiento REAL de la internación (mínimo INGRESO_CAMA por ID_Admmi)
primer_ingreso_real = (
    df.groupby("ID_Admmi")["INGRESO_CAMA"]
    .transform("min")
)

df["flag_ingreso"] = (
    (df["INGRESO_CAMA"] == primer_ingreso_real) &   # SOLO el más antiguo
    (df["INGRESO_CAMA"].dt.date == df["fecha_movimiento"])  # y ocurrió hoy
)


# PASE DE = hoy ingreso a ESTE servicio y vengo de OTRO servicio previo
df["flag_pase_de"] = (
    (df["INGRESO_CAMA"].dt.date == df["fecha_movimiento"]) &
    (df["Sector_anterior"].notna()) &
    (df["Sector_anterior"] != df["Sector"])
)

# ======= ALTAS (más confiable) =======
altas_validas = [
    "Alta médica hospitalaria",
    "Alta con aislamiento (detalle motivo aislamiento)",
    "Derivación por sistema de cobertura en salud",
    "Alta voluntaria"
]

df["flag_alta"] = (
    (df["GIRO_CAMA"].dt.date == df["fecha_movimiento"]) &
    (df["AltaMedica"] == 1) &
    (df["Egreso"].isin(altas_validas))
)

# ======= DEFUNCIONES =======
df["flag_def"] = (
    (df["GIRO_CAMA"].dt.date == df["fecha_movimiento"]) &
    (df["Egreso"].str.lower().str.strip() == "óbito")
)

# PASE A = hoy GIRO_CAMA es hoy y voy a OTRO servicio
df["flag_pase_a"] = (
    (df["GIRO_CAMA"].dt.date == df["fecha_movimiento"]) &
    (df["Sector_siguiente"].notna()) &
    (df["Sector_siguiente"] != df["Sector"])
)

# Ing/Eg Día
df["flag_ing_eg_dia"] = (
    (df["INGRESO_CAMA"] == df["fecha_censo"]) &
    (df["GIRO_CAMA"] == df["fecha_censo"])
)

# --------------------------------------------------
# 7) CABECERA DEL CENSO
# --------------------------------------------------

print("Generando cabecera del censo...")

cabecera = (
    df.groupby(["fecha_censo", "Sector"], as_index=False)
    .agg(
        exist_0hs=("flag_exist_0hs", "sum"),
        ingresos=("flag_ingreso", "sum"),
        pases_de=("flag_pase_de", "sum"),
        altas=("flag_alta", "sum"),
        defunciones=("flag_def", "sum"),
        pases_a=("flag_pase_a", "sum"),
        exist_24hs=("flag_exist_24hs", "sum"),
        ing_eg_dia=("flag_ing_eg_dia", "sum"),
        pac_dia=("ID_Admmi", "nunique"),
    )
)

# --------------------------------------------------
# 8) DETALLE NOMINAL (SOLO MOVIMIENTOS DEL DÍA)
# --------------------------------------------------

print("Generando detalle nominal...")

detalle = (
    df.loc[
        df["flag_ingreso"] |
        df["flag_pase_de"] |
        df["flag_alta"] |
        df["flag_def"] |
        df["flag_pase_a"]
    ]
    .sort_values(["fecha_censo", "Sector", "Habitac"])
    [[
        "fecha_censo",
        "Sector",
        "Habitac",
        "NumDoc",
        "Paciente",
        "INGRESO_CAMA",
        "Diagnost",
        "flag_ingreso",
        "flag_pase_de",
        "flag_alta",
        "flag_def",
        "flag_pase_a",
        "Sector_anterior",
        "Sector_siguiente",
    ]]
    .reset_index(drop=True)
)

# --------------------------------------------------
# 9) GUARDAR RESULTADOS
# --------------------------------------------------

print("Guardando resultados...")

cabecera.to_parquet("outputs/censo_cabecera_2025.parquet", index=False)
detalle.to_parquet("outputs/censo_detalle_2025.parquet", index=False)

print("✅ Paso 3 terminado con éxito!")
print(f" - Fechas: {cabecera['fecha_censo'].nunique()}")
print(f" - Servicios: {cabecera['Sector'].nunique()}")
print(f" - Filas cabecera: {cabecera.shape[0]}")
print(f" - Filas detalle: {detalle.shape[0]}")

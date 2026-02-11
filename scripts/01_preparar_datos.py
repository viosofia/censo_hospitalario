# ============================================
# 01_preparar_datos.py  (VERSIÓN REINICIADA Y CONSISTENTE)
# Paso 1: Leer, limpiar y ordenar la base anual
# ============================================

import pandas as pd
import numpy as np

# --------------------------------------------------
# 1) Leer la base anual
# --------------------------------------------------

ruta_archivo = "data/Movimiento_Internacion_2025.xlsx"

print("Leyendo archivo Excel - hoja 'DATOS Sin FIltrar'...")
df = pd.read_excel(ruta_archivo, sheet_name="DATOS Sin FIltrar")

print("Filas originales:", df.shape[0])
print("Columnas originales:", df.shape[1])

# --------------------------------------------------
# 2) Convertir columnas de fecha
# --------------------------------------------------

print("Convirtiendo fechas a datetime...")

df["INGRESO_CAMA"] = pd.to_datetime(df["INGRESO_CAMA"], errors="coerce")
df["GIRO_CAMA"] = pd.to_datetime(df["GIRO_CAMA"], errors="coerce")
df["Fech_Adm"] = pd.to_datetime(df["Fech_Adm"], errors="coerce")
df["Nacido"] = pd.to_datetime(df["Nacido"], errors="coerce")

# --------------------------------------------------
# 3) Regla CLAVE: fecha real de internación = INGRESO_CAMA
# --------------------------------------------------

print("Aplicando regla: fecha real de internación = INGRESO_CAMA")

# Si por algún motivo INGRESO_CAMA está vacía, usamos Fech_Adm como respaldo
df["INGRESO_CAMA"] = df["INGRESO_CAMA"].fillna(df["Fech_Adm"])

# --------------------------------------------------
# 4) Ordenar movimientos por paciente y fecha REAL de movimiento
# --------------------------------------------------

print("Ordenando movimientos por ID_Admmi e INGRESO_CAMA...")

df = (
    df
    .sort_values(["ID_Admmi", "INGRESO_CAMA", "GIRO_CAMA"])
    .reset_index(drop=True)
)

# --------------------------------------------------
# 5) Crear número de movimiento por internación (orden temporal)
# --------------------------------------------------

print("Asignando orden de movimientos dentro de cada internación...")

df["orden_mov"] = (
    df
    .groupby("ID_Admmi")
    .cumcount() + 1
)

# --------------------------------------------------
# 6) CALCULAR EL INGRESO REAL POR PACIENTE (TU REGLA CENTRAL)
# --------------------------------------------------

print("Calculando INGRESO REAL por paciente (mínimo INGRESO_CAMA)...")

df["ingreso_real_paciente"] = (
    df
    .groupby("ID_Admmi")["INGRESO_CAMA"]
    .transform("min")
)

# Marca explícita de “este es el ingreso real al hospital”
df["es_ingreso_real"] = (
    df["INGRESO_CAMA"] == df["ingreso_real_paciente"]
)

# --------------------------------------------------
# 7) Normalizar columnas de texto clave
# --------------------------------------------------

print("Normalizando columna Egreso y textos clave...")

df["Egreso"] = (
    df["Egreso"]
    .astype(str)
    .str.strip()
    .replace(["NULL", "null", "None", "nan", "NaN", ""], np.nan)
)

df["Notas_Intern"] = df["Notas_Intern"].replace(
    ["NULL", "null", "None", "nan", ""], np.nan
)

df["NOTAS_Admi"] = df["NOTAS_Admi"].replace(
    ["NULL", "null", "None", "nan", ""], np.nan
)

# Limpiar espacios en Sector
df["Sector"] = df["Sector"].astype(str).str.strip()

# --------------------------------------------------
# 8) Convertir columnas de texto a str (excepto fechas)
# --------------------------------------------------

print("Forzando tipos de texto para evitar problemas con Parquet...")

columnas_object = df.select_dtypes(include=["object"]).columns

columnas_fecha = ["INGRESO_CAMA", "GIRO_CAMA", "Fech_Adm", "Nacido"]

columnas_a_convertir = [
    col for col in columnas_object if col not in columnas_fecha
]

for col in columnas_a_convertir:
    df[col] = df[col].astype(str)

# --------------------------------------------------
# 9) Guardar base preparada
# --------------------------------------------------

ruta_salida = "outputs/base_preparada.parquet"

print("Guardando base preparada en:", ruta_salida)

df.to_parquet(ruta_salida, index=False)

print("\n✅ Paso 1 terminado con éxito!")
print(f"   - Filas procesadas: {df.shape[0]:,}")
print(f"   - Columnas finales: {df.shape[1]}")

# ==========================================================
# 02_movimientos_por_dia.py  (VERSIÓN REINICIADA Y CONSISTENTE)
# Paso 2: Expandir cada movimiento a nivel DIARIO
# ==========================================================

import pandas as pd
import numpy as np

# --------------------------------------------------
# 1) Leer la base preparada
# --------------------------------------------------

print("Leyendo base preparada...")
df = pd.read_parquet("outputs/base_preparada.parquet")

print(f"Filas en base preparada: {df.shape[0]:,}")

# Asegurarnos de que las fechas son datetime
df["INGRESO_CAMA"] = pd.to_datetime(df["INGRESO_CAMA"])
df["GIRO_CAMA"] = pd.to_datetime(df["GIRO_CAMA"])

# --------------------------------------------------
# 2) Definir hasta qué fecha expandimos
# --------------------------------------------------

# Usamos la fecha máxima de INGRESO_CAMA como tope de expansión
fecha_max = df["INGRESO_CAMA"].max().normalize()
print(f"Fecha máxima en la base (tope de expansión): {fecha_max.date()}")

# --------------------------------------------------
# 3) Función para expandir un movimiento a días
# --------------------------------------------------

def expandir_por_dia(fila, fecha_maxima):
    """
    Toma UNA fila (un movimiento de cama) y devuelve
    varias filas: una por cada día que el paciente debe
    aparecer en el censo de ese servicio.

    REGLA DEL CENSO QUE VAMOS A USAR:
    - El paciente cuenta en el servicio desde INGRESO_CAMA
    - Hasta el día ANTERIOR a GIRO_CAMA
      (porque GIRO_CAMA marca el día que ya se fue).
    - Si no hay GIRO_CAMA (sigue internado), expandimos hasta fecha_maxima.
    """

    fecha_inicio = fila["INGRESO_CAMA"]
    fecha_fin = fila["GIRO_CAMA"]

    # Si no hay GIRO_CAMA, asumimos que sigue internado hasta fecha_maxima
    if pd.isna(fecha_fin):
        fecha_fin = fecha_maxima

    # Si por error el inicio es posterior al fin, descartamos
    if fecha_inicio > fecha_fin:
        return pd.DataFrame()

    # Generamos el rango de fechas:
    # desde INGRESO_CAMA hasta el día ANTERIOR al GIRO_CAMA
    rango_fechas = pd.date_range(
        start=fecha_inicio.normalize(),
        end=(fecha_fin - pd.Timedelta(days=1)).normalize(),
        freq="D"
    )

    # Si no hay días para expandir, devolvemos vacío
    if len(rango_fechas) == 0:
        return pd.DataFrame()

    # Creamos mini-DataFrame con una fila por día
    df_expandido = pd.DataFrame({
        "fecha_censo": rango_fechas
    })

    # Copiamos TODAS las demás columnas originales a cada día
    for col in fila.index:
        df_expandido[col] = fila[col]

    return df_expandido

# --------------------------------------------------
# 4) Aplicar la expansión a toda la base
# --------------------------------------------------

print("Expandiendo movimientos a nivel diario...")
print("(Esto puede tardar algunos minutos...)")

lista_dfs = []

for idx, fila in df.iterrows():
    df_dias = expandir_por_dia(fila, fecha_max)
    if not df_dias.empty:
        lista_dfs.append(df_dias)

    # Mostrar progreso cada 1000 filas
    if (idx + 1) % 1000 == 0:
        print(f"  Procesadas {idx + 1:,} / {df.shape[0]:,} filas...")

df_dia = pd.concat(lista_dfs, ignore_index=True)

print("\n✅ Expansión completada!")
print(f"   - Filas originales: {df.shape[0]:,}")
print(f"   - Filas expandidas (por día): {df_dia.shape[0]:,}")
print(f"   - Promedio de días por movimiento: {df_dia.shape[0] / df.shape[0]:.1f}")

# --------------------------------------------------
# 5) Guardar resultado
# --------------------------------------------------

ruta_salida = "outputs/movimientos_por_dia.parquet"
print(f"\nGuardando en: {ruta_salida}")

df_dia.to_parquet(ruta_salida, index=False)

print("\n✅ Paso 2 terminado con éxito!")

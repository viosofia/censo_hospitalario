# ==========================================================
# 05_front_censo.py  (VERSIÓN ESTABLE PARA TU PIPELINE ACTUAL)
# ==========================================================

import streamlit as st
import pandas as pd
import numpy as np

# --------------------------------------------------
# CONFIGURACIÓN DE LA PÁGINA
# --------------------------------------------------
st.set_page_config(
    page_title="Censo Diario Hospitalario",
    layout="wide"
)

st.title("📋 Censo Diario Hospitalario")

# --------------------------------------------------
# 1) CARGAR DATOS (LO QUE YA GENERA TU PASO 03)
# --------------------------------------------------

@st.cache_data
def cargar_datos():
    cabecera = pd.read_parquet("outputs/censo_cabecera_2025.parquet")
    detalle = pd.read_parquet("outputs/censo_detalle_2025.parquet")

    cabecera["fecha_censo"] = pd.to_datetime(cabecera["fecha_censo"])
    detalle["fecha_censo"] = pd.to_datetime(detalle["fecha_censo"])
    detalle["INGRESO_CAMA"] = pd.to_datetime(detalle["INGRESO_CAMA"])

    return cabecera, detalle


with st.spinner("Cargando datos del censo..."):
    cabecera, detalle = cargar_datos()

# --------------------------------------------------
# 2) SELECTORES (FECHA Y SERVICIO)
# --------------------------------------------------

st.sidebar.header("🔍 Seleccionar Censo")

fechas_disponibles = sorted(cabecera["fecha_censo"].dt.date.unique())

fecha_seleccionada = st.sidebar.date_input(
    "📅 Elegí la fecha del censo:",
    value=fechas_disponibles[-1],
    min_value=fechas_disponibles[0],
    max_value=fechas_disponibles[-1]
)

cab_dia = cabecera[
    cabecera["fecha_censo"].dt.date == fecha_seleccionada
].copy()

if cab_dia.empty:
    st.warning("No hay datos para esta fecha.")
    st.stop()

servicios = sorted(cab_dia["Sector"].unique())

servicio_seleccionado = st.sidebar.selectbox(
    "🏥 Elegí el servicio:",
    servicios
)

cab_serv = cab_dia[cab_dia["Sector"] == servicio_seleccionado]

# --------------------------------------------------
# 3) MOSTRAR CABECERA
# --------------------------------------------------

st.subheader(f"📊 Cabecera del Censo — {servicio_seleccionado} ({fecha_seleccionada})")

if cab_serv.empty:
    st.warning("No hay datos para este servicio en esta fecha.")
else:
    cab_mostrar = cab_serv.rename(columns={
        "exist_0hs": "Exist. 0hs",
        "ingresos": "Ingresos",
        "pases_de": "Pases de",
        "altas": "Altas",
        "defunciones": "Def.",
        "pases_a": "Pases a",
        "exist_24hs": "Exist. 24hs",
        "ing_eg_dia": "Ing/Eg Día",
        "pac_dia": "Pac. Día"
    })[[
        "Exist. 0hs",
        "Ingresos",
        "Pases de",
        "Altas",
        "Def.",
        "Pases a",
        "Exist. 24hs",
        "Ing/Eg Día",
        "Pac. Día"
    ]]

    st.dataframe(cab_mostrar, use_container_width=True, hide_index=True)

    # Verificar ecuación del censo
    exist_0 = cab_mostrar["Exist. 0hs"].iloc[0]
    ingresos = cab_mostrar["Ingresos"].iloc[0]
    pases_de = cab_mostrar["Pases de"].iloc[0]
    altas = cab_mostrar["Altas"].iloc[0]
    defunciones = cab_mostrar["Def."].iloc[0]
    pases_a = cab_mostrar["Pases a"].iloc[0]
    exist_24 = cab_mostrar["Exist. 24hs"].iloc[0]

    resultado = exist_0 + ingresos + pases_de - altas - defunciones - pases_a

    st.info(
        f"**Verificación:** {exist_0} + {ingresos} + {pases_de} "
        f"- {altas} - {defunciones} - {pases_a} = **{resultado}** "
        f"(Exist. 24hs = {exist_24})"
    )

    if resultado == exist_24:
        st.success("✅ La ecuación del censo cuadra perfectamente!")
    else:
        st.error(f"⚠️ Diferencia: {resultado - exist_24}")

# --------------------------------------------------
# 4) MOSTRAR DETALLE (SOLO MOVIMIENTOS DEL DÍA)
# --------------------------------------------------

st.subheader(f"📋 Detalle de movimientos — {servicio_seleccionado} ({fecha_seleccionada})")

det_dia = detalle[
    (detalle["fecha_censo"].dt.date == fecha_seleccionada) &
    (detalle["Sector"] == servicio_seleccionado)
].copy()

if det_dia.empty:
    st.info("No hay movimientos de pacientes en este servicio para esta fecha.")
else:
    # Preparar columnas para visualización
    det_dia["Ingreso"] = det_dia["INGRESO_CAMA"].dt.date.where(det_dia["flag_ingreso"])
    det_dia["Pase de"] = det_dia["Sector_anterior"].where(det_dia["flag_pase_de"])
    det_dia["Alta"] = np.where(det_dia["flag_alta"], "ALTA", "")
    det_dia["Defunción"] = np.where(det_dia["flag_def"], fecha_seleccionada, None)
    det_dia["Pase a"] = det_dia["Sector_siguiente"].where(det_dia["flag_pase_a"])

    # Ordenar por cama
    det_dia = det_dia.sort_values("Habitac")

    # Seleccionar columnas finales
    detalle_final = det_dia[[
        "Habitac",
        "NumDoc",
        "Paciente",
        "Diagnost",
        "Ingreso",
        "Pase de",
        "Alta",
        "Defunción",
        "Pase a"
    ]].rename(columns={
        "Habitac": "Cama",
        "NumDoc": "Nº Hist. Clín.",
        "Paciente": "Apellido y nombre",
        "Diagnost": "Diagnóstico"
    })

    st.dataframe(detalle_final, use_container_width=True, hide_index=True)

    st.write(f"**Total de movimientos:** {len(detalle_final)}")

# --------------------------------------------------
# 5) EXPORTAR A EXCEL
# --------------------------------------------------

st.subheader("📥 Exportar este día a Excel")

if st.button("📥 Descargar Excel de este día"):

    archivo = f"outputs/Censo_{servicio_seleccionado}_{fecha_seleccionada}.xlsx"

    with pd.ExcelWriter(archivo, engine="openpyxl") as writer:
        cab_mostrar.to_excel(writer, sheet_name="Cabecera", index=False)
        if not det_dia.empty:
            detalle_final.to_excel(writer, sheet_name="Detalle", index=False)

    st.success(f"✅ Archivo guardado en: `{archivo}`")

    with open(archivo, "rb") as f:
        st.download_button(
            label="⬇️ Descargar archivo",
            data=f,
            file_name=f"Censo_{servicio_seleccionado}_{fecha_seleccionada}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# --------------------------------------------------
# 6) INFO DEL CENSO
# --------------------------------------------------

with st.expander("ℹ️ Información sobre el censo"):
    st.markdown("""
    ### Definiciones:

    - **Exist. 0hs**: Pacientes que ya estaban en el servicio al inicio del día  
    - **Ingresos**: Pacientes que ingresaron al hospital ese día (primer servicio)  
    - **Pases de**: Pacientes que llegaron desde otro servicio  
    - **Altas**: Pacientes que fueron dados de alta  
    - **Def.**: Defunciones ocurridas en el servicio  
    - **Pases a**: Pacientes que fueron transferidos a otro servicio  
    - **Exist. 24hs**: Pacientes que siguen en el servicio al final del día  
    - **Ing/Eg Día**: Pacientes que ingresaron y egresaron el mismo día  
    - **Pac. Día**: Total de pacientes únicos que pasaron por el servicio  

    ### Ecuación del censo:

    ```
    Exist. 0hs + Ingresos + Pases de - Altas - Def. - Pases a = Exist. 24hs
    ```

    ### ¿Qué aparece en el detalle?

    El detalle muestra SOLO los pacientes con **movimientos ese día**:
    - Ingresos  
    - Pases desde otros servicios  
    - Altas  
    - Defunciones  
    - Pases a otros servicios  

    **NO aparecen** los pacientes que ya estaban desde antes sin novedades.
    """)

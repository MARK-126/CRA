import streamlit as st
from streamlit_folium import st_folium

from src.charts import (
    PLOTLY_CONFIG,
    grafico_financiamiento,
    grafico_gestion,
    grafico_por_departamento,
    grafico_tasa,
)
from src.data_loader import DATA_SOURCES, cargar_departamentos, cargar_establecimientos, cargar_resumen
from src.formatting import fmt, fmt_int
from src.map_builder import crear_mapa

st.set_page_config(page_title="Salud Mendoza", page_icon="🏥", layout="wide")

# Métricas para colorear los departamentos en el mapa:
# texto del botón -> columna de data/resumen_departamentos.csv
METRICAS_MAPA = {
    "Superficie por establecimiento": "km2_por_establecimiento",
    "Establecimientos cada 10.000 hab.": "tasa_10k",
}


@st.cache_data
def cargar_datos():
    return cargar_establecimientos(), cargar_departamentos(), cargar_resumen()


try:
    establecimientos, departamentos, resumen = cargar_datos()
except FileNotFoundError:
    st.error("Faltan los datos procesados. Ejecutá el notebook `notebooks/preparar_datos.ipynb`.")
    st.stop()

st.sidebar.title("Navegación")
pagina = st.sidebar.radio(
    "Selecciona una sección:",
    ["Inicio", "Mapa e Interactividad", "Estadísticas y Conclusiones"],
)


if pagina == "Inicio":
    st.caption("PROYECTO INTEGRADOR · CRA 2025")
    st.title("Análisis territorial de centros de salud en Mendoza")
    st.write(
        "Exploración geoespacial y estadística de los efectores del sistema de salud, "
        "su distribución territorial y accesibilidad poblacional. "
        "Usá el menú lateral para explorar el mapa y los gráficos."
    )

    st.subheader("Hallazgos principales")
    col1, col2, col3 = st.columns(3)

    with col1.container(border=True):
        st.markdown("## :violet[68,8%]")
        st.write(
            "de los establecimientos está en el **Gran Mendoza**, "
            "que ocupa solo el **9,8%** del territorio provincial."
        )

    with col2.container(border=True):
        st.markdown("## :green[7,4%]")
        st.write(
            "del territorio queda a **menos de 5 km** de algún establecimiento. "
            "En Malargüe hay uno cada **750 km²**."
        )

    with col3.container(border=True):
        st.markdown("## :orange[77,9%]")
        st.write(
            "de los establecimientos es de **gestión privada**. "
            "Fuera del Gran Mendoza, lo público sube al **39,9%**."
        )

    st.write("**Fuentes de datos** (se abren en otra pestaña):")
    columnas = st.columns(len(DATA_SOURCES))
    for columna, (nombre, url) in zip(columnas, DATA_SOURCES.items()):
        columna.link_button(f"{nombre} ↗", url, width="stretch")


elif pagina == "Mapa e Interactividad":
    st.title("Mapa de cobertura y efectores de salud")

    # --- Filtros (vacío = mostrar todo) ---
    st.sidebar.subheader("Filtros del mapa")
    st.sidebar.caption("Sin selección se muestran todas las opciones.")

    lista_departamentos = sorted(establecimientos["departamento"].unique())
    lista_tipos = sorted(establecimientos["tipologia_nombre"].unique())

    deptos_elegidos = st.sidebar.multiselect("Departamento", lista_departamentos, placeholder="Todos")
    gestiones_elegidas = st.sidebar.multiselect("Gestión", ["Pública", "Privada"], placeholder="Todas")
    tipos_elegidos = st.sidebar.multiselect("Tipo de establecimiento", lista_tipos, placeholder="Todos")
    radio_km = st.sidebar.slider("Radio de cobertura (km)", 0.0, 10.0, 0.0, step=0.5)

    filtrados = establecimientos
    deptos_visibles = departamentos
    resumen_visible = resumen

    if deptos_elegidos:
        filtrados = filtrados[filtrados["departamento"].isin(deptos_elegidos)]
        deptos_visibles = deptos_visibles[deptos_visibles["departamento"].isin(deptos_elegidos)]
        resumen_visible = resumen_visible[resumen_visible["departamento"].isin(deptos_elegidos)]
    if gestiones_elegidas:
        filtrados = filtrados[filtrados["gestion"].isin(gestiones_elegidas)]
    if tipos_elegidos:
        filtrados = filtrados[filtrados["tipologia_nombre"].isin(tipos_elegidos)]

    # --- Cifras que cambian con los filtros ---
    col1, col2, col3 = st.columns(3)
    col1.metric("Establecimientos", fmt_int(len(filtrados)), border=True)

    if len(filtrados) > 0:
        porcentaje_publico = (filtrados["gestion"] == "Pública").mean() * 100
        km2_por_establecimiento = resumen_visible["area_km2"].sum() / len(filtrados)
        col2.metric("De gestión pública", f"{fmt(porcentaje_publico)}%", border=True)
        col3.metric("Superficie por establecimiento", f"{fmt_int(km2_por_establecimiento)} km²", border=True)
    else:
        col2.metric("De gestión pública", "—", border=True)
        col3.metric("Superficie por establecimiento", "—", border=True)

    # --- Mapa ---
    metrica = st.segmented_control(
        "Colorear departamentos por",
        list(METRICAS_MAPA),
        default="Superficie por establecimiento",
    )
    st.caption(
        ":violet[●] Gestión pública · :orange[●] Gestión privada · "
        "Los círculos con número agrupan establecimientos cercanos · "
        "En los departamentos, un color más intenso indica un valor más alto."
    )

    with st.spinner("Cargando mapa..."):
        mapa = crear_mapa(filtrados, deptos_visibles, resumen_visible, METRICAS_MAPA.get(metrica), radio_km)
        st_folium(mapa, width="100%", height=550, returned_objects=[])

    # --- Tabla ---
    st.subheader("Listado de establecimientos")
    tabla = filtrados[[
        "establecimiento_nombre", "departamento", "gestion",
        "origen_financiamiento", "tipologia_nombre", "domicilio",
    ]]
    tabla = tabla.rename(columns={
        "establecimiento_nombre": "Nombre",
        "departamento": "Departamento",
        "gestion": "Gestión",
        "origen_financiamiento": "Financiamiento",
        "tipologia_nombre": "Tipo",
        "domicilio": "Dirección",
    })
    st.dataframe(tabla, hide_index=True)


elif pagina == "Estadísticas y Conclusiones":
    st.title("Análisis estadístico y diagnóstico")

    tab1, tab2 = st.tabs(["Gráficos de distribución", "Diagnóstico y conclusiones"])

    with tab1:
        col1, col2 = st.columns([3, 2], gap="large")
        with col1:
            st.markdown("##### Capital concentra el 28,7% de los establecimientos de la provincia")
            st.caption("Establecimientos por departamento, según gestión")
            st.plotly_chart(grafico_por_departamento(establecimientos), config=PLOTLY_CONFIG)
        with col2:
            st.markdown("##### El 77,9% de los establecimientos es de gestión privada")
            st.caption("Gestión pública vs. privada")
            st.plotly_chart(grafico_gestion(establecimientos), config=PLOTLY_CONFIG)

        st.divider()

        col3, col4 = st.columns([2, 3], gap="large")
        with col3:
            st.markdown("##### Privado y Provincial explican el 90,4% del total")
            st.caption("Establecimientos según origen de financiamiento · :violet[pública] · :orange[privada]")
            st.plotly_chart(grafico_financiamiento(establecimientos), config=PLOTLY_CONFIG)
        with col4:
            st.markdown(
                "##### Capital tiene 3,2 veces más establecimientos por habitante "
                "que Godoy Cruz, el segundo"
            )
            st.caption("Establecimientos cada 10.000 habitantes (Censo 2022)")
            st.plotly_chart(grafico_tasa(resumen), config=PLOTLY_CONFIG)

        st.caption(
            "Establecimientos: todo el padrón REFES de Mendoza, incluidos laboratorios, "
            "residencias y centros de diagnóstico, no solo centros de atención primaria."
        )

    with tab2:
        st.subheader("Diagnóstico de cobertura territorial")
        st.markdown("""
A partir del análisis geográfico y estadístico de los efectores en Mendoza, se desprenden las siguientes observaciones clave:

* **Concentración en el Gran Mendoza:** sus seis departamentos ocupan apenas el 9,8% del territorio provincial, pero reúnen al 63,1% de la población y al 68,8% de los establecimientos. Capital sola registra 685 establecimientos, 59,5 cada 10.000 habitantes: la tasa más alta de la provincia, muy por encima del resto. En el otro extremo, Las Heras tiene la tasa más baja (3,9 cada 10.000 habitantes).
* **Desiertos de cobertura rural:** la tasa por habitante esconde el problema de la distancia. Malargüe tiene 16,8 establecimientos cada 10.000 habitantes (la 3.ª tasa más alta), pero cuenta con un solo establecimiento cada 750 km², y un radio de 5 km alrededor de cada uno cubre solo el 2,0% de su superficie. En toda la provincia, apenas el 7,4% del territorio queda a menos de 5 km de algún establecimiento. Los departamentos con más superficie por establecimiento son Malargüe, La Paz, Santa Rosa y San Carlos.
* **Predominancia del sector privado:** el 77,9% de los establecimientos es de gestión privada, y el 76,0% de ellos está en el Gran Mendoza, donde lo público representa solo el 14,0%. Fuera del Gran Mendoza el peso del sector público sube al 39,9%: la oferta privada se concentra en la zona urbana y el Estado tiene un rol mucho mayor en el interior provincial.
""")
        st.caption(
            "Cifras calculadas en `notebooks/preparar_datos.ipynb`. Los conteos incluyen todos los "
            "establecimientos del padrón REFES. Se considera privada toda gestión no estatal, "
            "incluidas obras sociales y mutuales."
        )

        st.subheader("Propuestas de políticas públicas")
        st.markdown("""
1. **Unidades sanitarias móviles:** diseñar recorridos planificados de atención primaria por los parajes rurales de Malargüe, La Paz, Santa Rosa y San Carlos, los departamentos con más superficie por establecimiento.
2. **Optimización del transporte sanitario:** reforzar la flota de ambulancias y el sistema de traslados programados en los departamentos periféricos para asegurar la conexión con los hospitales de cabecera.
3. **Fomento de la telemedicina:** implementar puntos de consulta digital en centros de salud rurales, permitiendo diagnósticos y seguimientos de especialistas desde el Gran Mendoza sin obligar al paciente a trasladarse.
""")

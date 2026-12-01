import streamlit as st
from streamlit_folium import st_folium

from src.analysis import compute_diagnosis, coverage_percent, coverage_polygon, department_stats
from src.data_loader import DATA_SOURCES, load_departments, load_health_centers, POPULATION_DATA
from src.formatting import enumerar, fmt, fmt_int
from src.map_builder import CHOROPLETH_METRICS, build_map
from src.sectors import GESTIONES, PRIVATE, PUBLIC, SECTOR_COLORS, gestion
from src.charts import (
    PLOTLY_CONFIG,
    build_centers_by_dept_chart,
    build_sector_donut_chart,
    build_financing_breakdown_chart,
    build_centers_per_capita_chart,
)

st.set_page_config(
    page_title="Salud Mendoza",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="auto",
)

# Colores y tipografía base vienen de .streamlit/config.toml; acá solo
# ajustes que el tema no cubre.
st.markdown("""
<style>
    div[data-testid="stMetric"] {
        background: rgba(24, 24, 27, 0.5);
        border: 1px solid #27272a;
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
    }
    div[data-testid="stMetricValue"],
    div[data-testid="stMetricValue"] * {
        font-size: 1.6rem !important;
        font-weight: 800 !important;
        color: #fafafa !important;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.85rem !important;
        color: #a1a1aa !important;
        font-weight: 500 !important;
    }

    /* Chips de fuentes en la portada: son enlaces a la página de cada dato. */
    a.source-chip {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        color: #a1a1aa !important;
        text-decoration: none !important;
        padding: 3px 11px;
        border-radius: 20px;
        font-size: 0.78rem;
        transition: border-color 0.15s, color 0.15s;
    }
    a.source-chip:hover,
    a.source-chip:focus-visible {
        border-color: #6366f1;
        color: #fafafa !important;
    }

    hr { margin: 1.5rem 0 !important; }

    header[data-testid="stHeader"] {
        border-bottom: 1px solid #27272a;
    }

    .block-container {
        max-width: 1200px !important;
        margin-left: auto !important;
        margin-right: auto !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }
</style>
""", unsafe_allow_html=True)

# Qué significa el color de los departamentos en cada métrica del mapa.
METRIC_HINTS = {
    "Superficie por establecimiento":
        "Más claro = más superficie por cada establecimiento, es decir, menos oferta cerca.",
    "Establecimientos cada 10.000 hab.":
        "Más claro = más establecimientos por habitante.",
}


@st.cache_data
def get_cached_data():
    gdf_deps = load_departments()
    df_centers = load_health_centers()
    return gdf_deps, df_centers


@st.cache_data
def get_cached_diagnosis():
    gdf_deps, df_centers = get_cached_data()
    return compute_diagnosis(df_centers, gdf_deps, POPULATION_DATA)


def eyebrow(text):
    """Etiqueta chica en mayúsculas que encabeza un bloque."""
    st.markdown(
        f'<p style="color:#818cf8; font-size:0.75rem; font-weight:700; letter-spacing:0.12em; '
        f'text-transform:uppercase; margin:0 0 0.75rem 0;">{text}</p>',
        unsafe_allow_html=True,
    )


def finding_card(value, text, color):
    """Tarjeta de hallazgo: una cifra grande y la frase que la explica."""
    st.markdown(
        f'<div style="background:rgba(24,24,27,0.5); border:1px solid #27272a; '
        f'border-left:4px solid {color}; border-radius:12px; padding:1.1rem 1.4rem; margin-bottom:0.8rem;">'
        f'<div style="font-size:2.6rem; font-weight:800; color:{color}; line-height:1.1;">{value}</div>'
        f'<div style="color:#d4d4d8; font-size:0.98rem; line-height:1.55; margin-top:0.35rem;">{text}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def chart_title(title, subtitle):
    """Título que dice la conclusión y, debajo, qué muestra el gráfico."""
    st.markdown(f"##### {title}")
    st.caption(subtitle)


def show_map_metrics(df_filtered, dept_stats, gdf_deps_filtered, coverage, radius_km):
    """Cuatro cifras sobre el mapa que cambian con los filtros."""
    n = len(df_filtered)
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Establecimientos", fmt_int(n))

    if n > 0:
        pct_publica = (df_filtered["origen_financiamiento"].apply(gestion) == PUBLIC).mean() * 100
        km2_por_establecimiento = dept_stats["area_km2"].sum() / n
        col2.metric("De gestión pública", f"{fmt(pct_publica)}%")
        col3.metric(
            "Superficie por establecimiento", f"{fmt_int(km2_por_establecimiento)} km²",
            help="Superficie de los departamentos visibles dividida por la cantidad de establecimientos.",
        )
    else:
        col2.metric("De gestión pública", "—")
        col3.metric("Superficie por establecimiento", "—")

    if coverage is not None:
        radio = f"{radius_km:g}".replace(".", ",")
        col4.metric(
            f"Territorio a menos de {radio} km",
            f"{fmt(coverage_percent(coverage, gdf_deps_filtered))}%",
            help="Parte de la superficie visible que queda dentro del radio de algún establecimiento.",
        )
    else:
        col4.metric(
            "Territorio cubierto", "—",
            help="Elegí un radio de cobertura en el panel lateral para calcularlo.",
        )


try:
    gdf_deps, df_centers = get_cached_data()
except Exception as e:
    st.error(f"Error al cargar los datos: {e}")
    st.stop()

st.sidebar.title("Navegación")
page = st.sidebar.radio(
    "Selecciona una sección:",
    ["Inicio", "Mapa e Interactividad", "Estadísticas y Conclusiones"],
)


if page == "Inicio":
    d = get_cached_diagnosis()
    km = fmt(d["buffer_km"], 0)

    col_left, col_right = st.columns([1.2, 1], gap="medium")

    with col_left:
        st.markdown("""
        <div style="padding: 3rem 1.5rem 2rem 0; display: flex; flex-direction: column; justify-content: center; min-height: 480px;">
            <div style="
                display: inline-block;
                background: rgba(99, 102, 241, 0.05);
                border: 1px solid rgba(99, 102, 241, 0.25);
                border-radius: 6px;
                padding: 4px 14px;
                margin-bottom: 2rem;
                width: fit-content;
            ">
                <span style="color: #818cf8; font-size: 0.72rem; letter-spacing: 0.12em;
                             text-transform: uppercase; font-weight: 700;">
                    Proyecto Integrador · CRA 2025
                </span>
            </div>
            <div style="
                font-size: clamp(2.4rem, 5vw, 4.2rem);
                font-weight: 850;
                overflow-wrap: normal;
                word-break: normal;
                background: linear-gradient(135deg, #a5b4fc 0%, #6366f1 50%, #38bdf8 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                line-height: 1.08;
                letter-spacing: -0.03em;
                margin: 0 0 1.75rem 0;
            ">
                Análisis<br>Territorial de<br>Centros de Salud<br>en Mendoza
            </div>
            <p style="font-size: 1rem; color: #a1a1aa; line-height: 1.8; margin: 0 0 1.5rem 0; max-width: 420px;">
                Exploración geoespacial y estadística de los efectores del sistema de salud,
                su distribución territorial y accesibilidad poblacional.
            </p>
            <p style="font-size: 0.9rem; color: #71717a; margin: 0;">
                Usá el menú lateral para explorar el mapa y los gráficos.
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col_right:
        st.markdown("<div style='height: 3rem;'></div>", unsafe_allow_html=True)
        eyebrow("Hallazgos principales")

        finding_card(
            f"{fmt(d['gm_pct_est'])}%",
            f"de los establecimientos está en el Gran Mendoza, que ocupa solo el "
            f"<b>{fmt(d['gm_pct_area'])}%</b> del territorio provincial.",
            "#a5b4fc",
        )
        finding_card(
            f"{fmt(d['prov_cobertura'])}%",
            f"del territorio queda a menos de {km} km de algún establecimiento. "
            f"En {d['remote_name']} hay uno cada <b>{fmt_int(d['remote_km2'])} km²</b>.",
            "#5eead4",
        )
        finding_card(
            f"{fmt(d['pct_privada'])}%",
            f"de los establecimientos es de gestión privada. Fuera del Gran Mendoza, "
            f"lo público sube al <b>{fmt(d['pct_publica_resto'])}%</b>.",
            SECTOR_COLORS[PRIVATE],
        )

        chips = "".join(
            f'<a class="source-chip" href="{url}" target="_blank" rel="noopener noreferrer" '
            f'title="Abrir {name} en una pestaña nueva">{name} ↗</a>'
            for name, url in DATA_SOURCES.items()
        )
        st.markdown(
            f'<div style="display:flex; gap:0.4rem; flex-wrap:wrap; align-items:center; margin-top:0.6rem;">'
            f'<span style="color:#71717a; font-size:0.78rem; margin-right:0.2rem;">Fuentes:</span>{chips}</div>',
            unsafe_allow_html=True,
        )


elif page == "Mapa e Interactividad":
    st.title("Mapa de Cobertura y Efectores de Salud")

    st.sidebar.subheader("Filtros del mapa")
    st.sidebar.caption("Sin selección se muestran todas las opciones.")

    depts = sorted(df_centers["departamento_nombre"].unique())
    selected_depts = st.sidebar.multiselect("Departamento", depts, placeholder="Todos")

    selected_gestiones = st.sidebar.multiselect("Gestión", GESTIONES, placeholder="Todas")

    tipologies = sorted(df_centers["tipologia_nombre"].unique())
    selected_tipologies = st.sidebar.multiselect(
        "Tipo de establecimiento", tipologies, placeholder="Todos"
    )

    buffer_radius = st.sidebar.slider(
        "Radio de cobertura (km)", 0.0, 10.0, 0.0, step=0.5,
        help="Marca el área a menos de esa distancia de algún establecimiento.",
    )

    df_filtered = df_centers.copy()
    if selected_depts:
        df_filtered = df_filtered[df_filtered["departamento_nombre"].isin(selected_depts)]
    if selected_gestiones:
        df_filtered = df_filtered[
            df_filtered["origen_financiamiento"].apply(gestion).isin(selected_gestiones)
        ]
    if selected_tipologies:
        df_filtered = df_filtered[df_filtered["tipologia_nombre"].isin(selected_tipologies)]

    gdf_deps_filtered = gdf_deps.copy()
    if selected_depts:
        gdf_deps_filtered = gdf_deps_filtered[gdf_deps_filtered["nombre"].isin(selected_depts)]

    dept_stats = department_stats(df_filtered, gdf_deps_filtered, POPULATION_DATA)
    coverage = None
    if buffer_radius > 0 and not df_filtered.empty:
        coverage = coverage_polygon(df_filtered, buffer_radius)

    show_map_metrics(df_filtered, dept_stats, gdf_deps_filtered, coverage, buffer_radius)

    metric = st.segmented_control(
        "Colorear departamentos por",
        ["Ninguno", *CHOROPLETH_METRICS],
        default="Superficie por establecimiento",
    )
    if metric in METRIC_HINTS:
        st.caption(METRIC_HINTS[metric])

    map_placeholder = st.empty()
    map_placeholder.markdown("""
    <div style="
        height: 550px;
        background: #111114;
        border-radius: 12px;
        border: 1px solid #27272a;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 1.25rem;
    ">
        <div style="
            width: 48px; height: 48px;
            border: 3px solid #27272a;
            border-top-color: #6366f1;
            border-radius: 50%;
            animation: map-spin 0.75s linear infinite;
        "></div>
        <p style="color: #a1a1aa; font-size: 0.875rem; margin: 0; letter-spacing: 0.03em;">
            Cargando mapa...
        </p>
    </div>
    <style>
        @keyframes map-spin { to { transform: rotate(360deg); } }
    </style>
    """, unsafe_allow_html=True)

    m = build_map(df_filtered, dept_stats, coverage, metric)
    map_placeholder.empty()

    st.markdown("""
    <style>
    .folium-wrap { position: relative; }
    .folium-overlay {
        position: absolute; inset: 0;
        background: #111114;
        display: flex; flex-direction: column;
        align-items: center; justify-content: center; gap: 1.25rem;
        z-index: 9999; border-radius: 8px;
        transition: opacity 0.4s ease;
    }
    @keyframes folium-spin { to { transform: rotate(360deg); } }
    </style>
    <script>
    (function () {
        const POLL_MS = 100;
        const MAX_WAIT = 15000;
        let elapsed = 0;

        function attachOverlay(iframe) {
            const wrap = iframe.closest('[data-testid="stIframe"]') || iframe.parentElement;
            if (!wrap || wrap.dataset.overlayAttached) return;
            wrap.dataset.overlayAttached = "1";
            wrap.style.position = "relative";

            const overlay = document.createElement("div");
            overlay.className = "folium-overlay";
            overlay.innerHTML = `
                <div style="width:48px;height:48px;border:3px solid #27272a;
                            border-top-color:#6366f1;border-radius:50%;
                            animation:folium-spin 0.75s linear infinite;"></div>
                <p style="color:#a1a1aa;font-size:0.875rem;margin:0;letter-spacing:0.03em;">
                    Cargando mapa...
                </p>`;
            wrap.appendChild(overlay);

            iframe.addEventListener("load", () => {
                overlay.style.opacity = "0";
                setTimeout(() => overlay.remove(), 400);
            }, { once: true });
        }

        function poll() {
            const iframe = document.querySelector('iframe[title="streamlit_folium.st_folium"]')
                        || document.querySelector('.stIframe iframe');
            if (iframe) {
                attachOverlay(iframe);
                return;
            }
            elapsed += POLL_MS;
            if (elapsed < MAX_WAIT) setTimeout(poll, POLL_MS);
        }

        poll();
    })();
    </script>
    """, unsafe_allow_html=True)

    st_folium(m, width="100%", height=550, returned_objects=[])

    st.subheader("Listado de Establecimientos")
    st.dataframe(
        df_filtered.assign(gestion=df_filtered["origen_financiamiento"].apply(gestion))[[
            "establecimiento_nombre",
            "departamento_nombre",
            "gestion",
            "origen_financiamiento",
            "tipologia_nombre",
            "domicilio",
        ]].rename(columns={
            "establecimiento_nombre": "Nombre",
            "departamento_nombre": "Departamento",
            "gestion": "Gestión",
            "origen_financiamiento": "Financiamiento",
            "tipologia_nombre": "Tipo",
            "domicilio": "Dirección",
        }),
        width="stretch",
        hide_index=True,
    )


elif page == "Estadísticas y Conclusiones":
    d = get_cached_diagnosis()
    st.title("Análisis Estadístico y Diagnóstico")

    tab1, tab2 = st.tabs(["Gráficos de Distribución", "Diagnóstico y Conclusiones"])

    with tab1:
        col1, col2 = st.columns([3, 2], gap="large")

        with col1:
            chart_title(
                f"{d['top_n_name']} concentra el {fmt(d['top_n_pct'])}% de los establecimientos de la provincia",
                "Establecimientos por departamento, según gestión",
            )
            fig1 = build_centers_by_dept_chart(df_centers)
            st.plotly_chart(fig1, width="stretch", config=PLOTLY_CONFIG)

        with col2:
            chart_title(
                f"El {fmt(d['pct_privada'])}% de los establecimientos es de gestión privada",
                "Gestión pública vs. privada",
            )
            fig2 = build_sector_donut_chart(df_centers)
            st.plotly_chart(fig2, width="stretch", config=PLOTLY_CONFIG)

        st.divider()

        col3, col4 = st.columns([2, 3], gap="large")

        with col3:
            chart_title(
                f"{enumerar(d['top2_origenes'])} explican el {fmt(d['top2_origenes_pct'])}% del total",
                "Establecimientos según origen de financiamiento",
            )
            fig3 = build_financing_breakdown_chart(df_centers)
            st.plotly_chart(fig3, width="stretch", config=PLOTLY_CONFIG)

        with col4:
            veces = d["top_tasa"] / d["second_tasa"]
            chart_title(
                f"{d['top_tasa_name']} tiene {fmt(veces)} veces más establecimientos por habitante "
                f"que {d['second_tasa_name']}, el segundo",
                "Establecimientos cada 10.000 habitantes (Censo 2022)",
            )
            fig4 = build_centers_per_capita_chart(df_centers, POPULATION_DATA)
            st.plotly_chart(fig4, width="stretch", config=PLOTLY_CONFIG)

        st.caption(
            "Establecimientos: todo el padrón REFES de Mendoza, incluidos laboratorios, "
            "residencias y centros de diagnóstico, no solo centros de atención primaria."
        )

    with tab2:
        km = fmt(d["buffer_km"], 0)

        st.subheader("Diagnóstico de Cobertura Territorial")
        st.markdown(f"""
        A partir del análisis geográfico y estadístico de los efectores en Mendoza, se desprenden las siguientes observaciones clave:

        *   **Concentración en el Gran Mendoza:** sus seis departamentos ocupan apenas el {fmt(d["gm_pct_area"])}% del territorio provincial, pero reúnen al {fmt(d["gm_pct_pob"])}% de la población y al {fmt(d["gm_pct_est"])}% de los establecimientos. {d["top_tasa_name"]} sola registra {d["top_tasa_n"]} establecimientos, {fmt(d["top_tasa"])} cada 10.000 habitantes: la tasa más alta de la provincia, muy por encima del resto. En el otro extremo, {d["lowest_name"]} tiene la tasa más baja ({fmt(d["lowest_tasa"])} cada 10.000 habitantes).
        *   **Desiertos de cobertura rural:** la tasa por habitante esconde el problema de la distancia. {d["remote_name"]} tiene {fmt(d["remote_tasa"])} establecimientos cada 10.000 habitantes (la {d["remote_rank"]}.ª tasa más alta), pero cuenta con un solo establecimiento cada {fmt_int(d["remote_km2"])} km², y un radio de {km} km alrededor de cada uno cubre solo el {fmt(d["remote_cobertura"])}% de su superficie. En toda la provincia, apenas el {fmt(d["prov_cobertura"])}% del territorio queda a menos de {km} km de algún establecimiento. Los departamentos con más superficie por establecimiento son {enumerar(d["most_remote_names"])}.
        *   **Predominancia del sector privado:** el {fmt(d["pct_privada"])}% de los establecimientos es de gestión privada, y el {fmt(d["pct_privada_en_gm"])}% de ellos está en el Gran Mendoza, donde lo público representa solo el {fmt(d["pct_publica_gm"])}%. Fuera del Gran Mendoza el peso del sector público sube al {fmt(d["pct_publica_resto"])}%: la oferta privada se concentra en la zona urbana y el Estado tiene un rol mucho mayor en el interior provincial.
        """)
        st.caption(
            "Los conteos incluyen todos los establecimientos del padrón REFES "
            "(también laboratorios, residencias y centros de diagnóstico). "
            "Se considera privada toda gestión no estatal, incluidas obras sociales y mutuales."
        )

        st.subheader("Propuestas de Políticas Públicas")
        st.markdown(f"""
        1.  **Unidades sanitarias móviles:** diseñar recorridos planificados de atención primaria por los parajes rurales de {enumerar(d["most_remote_names"])}, los departamentos con más superficie por establecimiento.
        2.  **Optimización del Transporte Sanitario:** Reforzar la flota de ambulancias y el sistema de traslados programados en los departamentos periféricos para asegurar la conexión con los hospitales de cabecera.
        3.  **Fomento de la Telemedicina:** Implementar puntos de consulta digital en centros de salud rurales, permitiendo diagnósticos y seguimientos de especialistas desde el Gran Mendoza sin obligar al paciente a trasladarse.
        """)

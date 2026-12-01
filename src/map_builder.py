from html import escape

import branca.colormap as cm
import folium
import geopandas as gpd
import pandas as pd
from folium.plugins import MarkerCluster

from src.analysis import METRIC_CRS
from src.formatting import fmt, fmt_int
from src.sectors import PRIVATE, PUBLIC, SECTOR_COLORS, gestion

# Carto ahora exige API key para sus mapas base; Esri Dark Gray es libre.
_ESRI_DARK = "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/{layer}/MapServer/tile/{{z}}/{{y}}/{{x}}"
_ESRI_ATTR = "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors"

_COVERAGE_COLOR = "#f4f4f5"
# Escala de verde azulado para colorear departamentos: no se confunde con
# el índigo (pública) ni con el ámbar (privada).
_CHOROPLETH_COLORS = ["#134e4a", "#115e59", "#0f766e", "#14b8a6", "#5eead4"]

# Métricas por las que se pueden colorear los departamentos:
# nombre visible -> columna de analysis.department_stats().
CHOROPLETH_METRICS = {
    "Superficie por establecimiento": "km2_por_establecimiento",
    "Establecimientos cada 10.000 hab.": "tasa",
}

# Clusters en gris neutro: los colores quedan reservados para la gestión.
_CLUSTER_ICON = """
function (cluster) {
    var n = cluster.getChildCount();
    var size = n < 10 ? 30 : n < 100 ? 36 : 44;
    return L.divIcon({
        html: '<div style="width:' + size + 'px;height:' + size + 'px;line-height:' + size + 'px;'
            + 'border-radius:50%;background:rgba(39,39,42,0.92);border:2px solid #a1a1aa;'
            + 'color:#fafafa;font:600 12px sans-serif;text-align:center;">' + n + '</div>',
        className: '',
        iconSize: L.point(size, size)
    });
}
"""


def _legend_html(show_coverage, color_scale=None):
    """Leyenda del mapa.

    color_scale: None, o (título, texto del valor mínimo, texto del valor máximo)
    cuando los departamentos están coloreados por una métrica.
    """
    def swatch(color, shape="50%"):
        return (
            f'<span style="display:inline-block;width:10px;height:10px;border-radius:{shape};'
            f'background:{color};margin-right:8px;vertical-align:middle;"></span>'
        )

    coverage_row = ""
    if show_coverage:
        coverage_row = f"<div>{swatch(_COVERAGE_COLOR, '3px')}Dentro del radio de cobertura</div>"

    scale_block = ""
    if color_scale is not None:
        title, min_text, max_text = color_scale
        gradient = ", ".join(_CHOROPLETH_COLORS)
        scale_block = f"""
        <div style="font-weight: 700; margin: 8px 0 4px;">{title}</div>
        <div style="height: 10px; border-radius: 3px; background: linear-gradient(90deg, {gradient});"></div>
        <div style="display: flex; justify-content: space-between; color: #a1a1aa;">
            <span>{min_text}</span><span>{max_text}</span>
        </div>
        """

    return f"""
    <div style="position: fixed; bottom: 28px; left: 12px; z-index: 9999;
                background: rgba(17, 17, 20, 0.92); border: 1px solid #3f3f46;
                border-radius: 8px; padding: 10px 14px;
                font: 12px/1.7 sans-serif; color: #e4e4e7;">
        <div style="font-weight: 700; margin-bottom: 2px;">Gestión</div>
        <div>{swatch(SECTOR_COLORS[PUBLIC])}{PUBLIC}</div>
        <div>{swatch(SECTOR_COLORS[PRIVATE])}{PRIVATE}</div>
        <div>{swatch("#3f3f46")}Grupo de establecimientos (el número indica cuántos)</div>
        {coverage_row}
        {scale_block}
    </div>
    """


def _short_value(column, value):
    """Valor corto para los extremos de la escala de la leyenda."""
    if column == "tasa":
        return fmt(value)
    return f"{fmt_int(value)} km²" if value >= 1 else f"{fmt(value)} km²"


def _describe(column, value):
    """Texto del tooltip para el valor de un departamento."""
    if pd.isna(value):
        return "Sin establecimientos"
    if column == "tasa":
        return f"{fmt(value)} establecimientos cada 10.000 hab."
    return f"1 establecimiento cada {_short_value(column, value)}"


def _add_departments(m, dept_stats, metric):
    """Dibuja los departamentos. Si se eligió una métrica, los colorea según su valor.

    Devuelve los datos para la escala de la leyenda, o None si no se colorearon.
    """
    deps = dept_stats[["nombre", "establecimientos", "geometry"]].copy()
    deps["detalle"] = [f"{fmt_int(n)} establecimientos" for n in deps["establecimientos"]]
    deps["valor"] = None
    colormap = None
    color_scale = None

    column = CHOROPLETH_METRICS.get(metric)
    if column is not None:
        values = dept_stats[column].dropna()
        # Para comparar hacen falta al menos dos valores distintos.
        if values.nunique() >= 2:
            # Escala por quintiles: cada color agrupa a una quinta parte de los
            # departamentos, así un valor extremo (Capital) no aplana al resto.
            colormap = cm.LinearColormap(
                _CHOROPLETH_COLORS, vmin=values.min(), vmax=values.max()
            ).to_step(n=5, method="quantiles", data=values)
            deps["valor"] = dept_stats[column]
            deps["detalle"] = [_describe(column, v) for v in dept_stats[column]]
            color_scale = (
                metric, _short_value(column, values.min()), _short_value(column, values.max()),
            )

    def style(feature):
        if colormap is None:
            return {"fillColor": "#6366f1", "color": "#818cf8", "weight": 1.5, "fillOpacity": 0.08}
        value = feature["properties"]["valor"]
        fill = "#3f3f46" if pd.isna(value) else colormap(value)
        return {"fillColor": fill, "color": "#0c0c0e", "weight": 1, "fillOpacity": 0.55}

    folium.GeoJson(
        deps,
        style_function=style,
        highlight_function=lambda x: {"weight": 3, "color": "#fafafa"},
        tooltip=folium.GeoJsonTooltip(fields=["nombre", "detalle"], labels=False),
    ).add_to(m)
    return color_scale


def build_map(df_centers, dept_stats, coverage=None, metric=None):
    """Mapa con departamentos, cobertura opcional y un punto por establecimiento.

    dept_stats: resultado de analysis.department_stats().
    coverage:   resultado de analysis.coverage_polygon(), o None.
    metric:     una clave de CHOROPLETH_METRICS para colorear, o None.
    """
    if dept_stats.empty:
        center = [-34.6, -68.5]
    else:
        min_x, min_y, max_x, max_y = dept_stats.total_bounds
        center = [(min_y + max_y) / 2, (min_x + max_x) / 2]
    # No usamos fit_bounds: dentro del iframe de streamlit-folium calcula el
    # zoom antes de que el mapa tenga su tamaño final.
    m = folium.Map(location=center, zoom_start=7, tiles=None)

    folium.TileLayer(
        tiles=_ESRI_DARK.format(layer="World_Dark_Gray_Base"),
        attr=_ESRI_ATTR, max_zoom=16,
    ).add_to(m)
    folium.TileLayer(
        tiles=_ESRI_DARK.format(layer="World_Dark_Gray_Reference"),
        attr=_ESRI_ATTR, overlay=True, control=False, max_zoom=16,
    ).add_to(m)

    color_scale = None
    if not dept_stats.empty:
        color_scale = _add_departments(m, dept_stats, metric)

    if coverage is not None:
        area = gpd.GeoSeries([coverage], crs=METRIC_CRS).to_crs("EPSG:4326").simplify(0.001)
        folium.GeoJson(
            area,
            style_function=lambda x: {
                "fillColor": _COVERAGE_COLOR, "color": _COVERAGE_COLOR,
                "weight": 1, "fillOpacity": 0.15,
            },
            interactive=False,
        ).add_to(m)

    marker_cluster = MarkerCluster(
        options={"showCoverageOnHover": False, "spiderfyOnMaxZoom": True},
        icon_create_function=_CLUSTER_ICON,
    ).add_to(m)

    for _, row in df_centers.iterrows():
        sector = row["origen_financiamiento"]
        tipo_gestion = gestion(sector)

        popup_html = f"""
        <div style="font-family: sans-serif; font-size: 12px; line-height: 1.6; padding: 6px; min-width: 200px;">
            <b style="color: #4f46e5; font-size: 13px;">{escape(str(row['establecimiento_nombre']))}</b><br><br>
            <b>Tipo:</b> {escape(str(row['tipologia_nombre']))}<br>
            <b>Gestión:</b> {tipo_gestion} ({escape(str(sector))})<br>
            <b>Dirección:</b> {escape(str(row['domicilio']))}
        </div>
        """

        color = SECTOR_COLORS[tipo_gestion]
        folium.CircleMarker(
            location=[row["latitud"], row["longitud"]],
            radius=6,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(marker_cluster)

    legend = _legend_html(coverage is not None, color_scale)
    m.get_root().html.add_child(folium.Element(legend))
    return m

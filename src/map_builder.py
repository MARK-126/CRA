import folium
from folium.plugins import MarkerCluster

from src.sectors import COLORES_GESTION


def crear_mapa(establecimientos, departamentos, resumen, colorear_por=None, radio_km=0):
    """Mapa con los departamentos y un punto por establecimiento.

    colorear_por: columna de `resumen` para colorear los departamentos, o None.
    radio_km:     si es mayor a 0, dibuja un círculo de ese radio en cada establecimiento.
    """
    # Mapa base gris claro de Esri: gratis y sin clave. Sobre fondo claro se
    # lee bien la leyenda de colores que agrega folium.Choropleth.
    mapa = folium.Map(location=[-34.6, -68.5], zoom_start=7, tiles="Esri.WorldGrayCanvas")

    # Para comparar colores hacen falta al menos dos departamentos.
    if colorear_por and len(resumen) >= 2:
        coropletico = folium.Choropleth(
            geo_data=departamentos,
            data=resumen,
            columns=["departamento", colorear_por],
            key_on="feature.properties.departamento",
            bins=5,
            fill_color="YlGnBu",
            fill_opacity=0.6,
            line_color="white",
        ).add_to(mapa)
        coropletico.geojson.add_child(folium.GeoJsonTooltip(["departamento"], labels=False))
    else:
        folium.GeoJson(
            departamentos,
            style_function=lambda x: {"color": "#6366f1", "weight": 1.5, "fillOpacity": 0.05},
            tooltip=folium.GeoJsonTooltip(["departamento"], labels=False),
        ).add_to(mapa)

    grupo = MarkerCluster().add_to(mapa)

    for _, fila in establecimientos.iterrows():
        color = COLORES_GESTION[fila["gestion"]]
        texto = (
            f"<b>{fila['establecimiento_nombre']}</b><br>"
            f"{fila['tipologia_nombre']}<br>"
            f"Gestión {fila['gestion'].lower()} ({fila['origen_financiamiento']})<br>"
            f"{fila['domicilio']}"
        )

        folium.CircleMarker(
            location=[fila["latitud"], fila["longitud"]],
            radius=6,
            color=color,
            fill=True,
            fill_opacity=0.85,
            popup=folium.Popup(texto, max_width=260),
        ).add_to(grupo)

        if radio_km > 0:
            folium.Circle(
                location=[fila["latitud"], fila["longitud"]],
                radius=radio_km * 1000,  # folium usa metros
                color="#6366f1",
                weight=0,
                fill=True,
                fill_opacity=0.1,
            ).add_to(mapa)

    return mapa

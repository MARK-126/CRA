import plotly.express as px

from src.formatting import fmt
from src.sectors import COLORES_GESTION

# Sin la barra de herramientas de Plotly: en una presentación distrae.
PLOTLY_CONFIG = {"displayModeBar": False}


def aplicar_estilo(fig, alto):
    """Fondo transparente y colores que combinan con el tema oscuro de la app."""
    fig.update_layout(
        height=alto,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#a1a1aa",
        separators=",.",  # coma decimal y punto de miles, como en español
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),  # leyenda arriba del gráfico
    )
    return fig


def grafico_por_departamento(establecimientos):
    """Barras: cuántos establecimientos tiene cada departamento, según gestión."""
    conteo = establecimientos.groupby(["departamento", "gestion"]).size().reset_index(name="cantidad")

    fig = px.bar(
        conteo,
        x="cantidad",
        y="departamento",
        color="gestion",
        orientation="h",
        color_discrete_map=COLORES_GESTION,
        labels={"cantidad": "Establecimientos", "departamento": "", "gestion": "Gestión"},
    )
    fig.update_yaxes(categoryorder="total ascending")  # el más grande arriba
    return aplicar_estilo(fig, 520)


def grafico_gestion(establecimientos):
    """Dona: qué parte de los establecimientos es pública y qué parte privada."""
    conteo = establecimientos["gestion"].value_counts().reset_index()

    fig = px.pie(
        conteo,
        names="gestion",
        values="count",
        color="gestion",
        color_discrete_map=COLORES_GESTION,
        hole=0.55,
    )
    # Etiquetas afuera de la dona: se leen bien sobre el fondo oscuro.
    fig.update_traces(textposition="outside", textinfo="percent+label")
    fig.update_layout(showlegend=False)
    return aplicar_estilo(fig, 400)


def grafico_financiamiento(establecimientos):
    """Barras: cuántos establecimientos hay por cada origen de financiamiento."""
    conteo = (
        establecimientos.groupby(["origen_financiamiento", "gestion"])
        .size()
        .reset_index(name="cantidad")
    )

    fig = px.bar(
        conteo,
        x="cantidad",
        y="origen_financiamiento",
        color="gestion",
        orientation="h",
        text_auto=True,
        color_discrete_map=COLORES_GESTION,
        labels={"cantidad": "Establecimientos", "origen_financiamiento": "", "gestion": "Gestión"},
    )
    fig.update_yaxes(categoryorder="total ascending")
    aplicar_estilo(fig, 520)
    # Sin leyenda: el gráfico es angosto y los colores se explican en el subtítulo.
    fig.update_layout(showlegend=False)
    return fig


def grafico_tasa(resumen):
    """Barras: establecimientos cada 10.000 habitantes, con el promedio provincial."""
    promedio = resumen["establecimientos"].sum() / resumen["poblacion"].sum() * 10000

    fig = px.bar(
        resumen.sort_values("tasa_10k"),
        x="tasa_10k",
        y="departamento",
        orientation="h",
        labels={"tasa_10k": "Establecimientos cada 10.000 habitantes", "departamento": ""},
    )
    fig.update_traces(marker_color="#818cf8")
    fig.add_vline(
        x=promedio,
        line_dash="dot",
        line_color="#a1a1aa",
        annotation_text=f"Promedio provincial: {fmt(promedio)}",
        annotation_position="bottom right",
    )
    return aplicar_estilo(fig, 520)

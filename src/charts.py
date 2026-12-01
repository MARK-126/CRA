import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from src.formatting import fmt
from src.sectors import GESTIONES, SECTOR_COLORS, SECTOR_TEXT_COLORS, gestion

# Misma tipografía que el resto de la app (Streamlit usa Source Sans).
_FONT = '"Source Sans", "Source Sans Pro", sans-serif'
_NEUTRAL = "#818cf8"
_GRID = "#27272a"

_LAYOUT_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#a1a1aa", family=_FONT, size=13),
    hoverlabel=dict(font_family=_FONT),
    margin=dict(l=10, r=10, t=30, b=10),
    separators=",.",  # coma decimal y punto de miles
)

# Sin la barra de herramientas de Plotly: en una presentación distrae.
PLOTLY_CONFIG = {"displayModeBar": False}


def _with_gestion(df_centers):
    df = df_centers.copy()
    df["Gestión"] = df["origen_financiamiento"].apply(gestion)
    return df


def build_centers_by_dept_chart(df_centers):
    df = _with_gestion(df_centers)
    counts = (
        df.groupby(["departamento_nombre", "Gestión"]).size()
        .rename("Cantidad").reset_index()
        .rename(columns={"departamento_nombre": "Departamento"})
    )
    totals = counts.groupby("Departamento")["Cantidad"].sum().sort_values(ascending=False)
    # En barras horizontales, el primero de category_orders queda arriba.
    order = totals.index.tolist()

    fig = px.bar(
        counts,
        y="Departamento",
        x="Cantidad",
        color="Gestión",
        orientation="h",
        color_discrete_map=SECTOR_COLORS,
        category_orders={"Departamento": order, "Gestión": GESTIONES},
    )
    fig.update_layout(
        **_LAYOUT_BASE,
        height=520,
        barmode="stack",
        legend=dict(orientation="h", title=None, x=0, y=1.06),
        xaxis=dict(
            showgrid=True, gridcolor=_GRID, color="#71717a", title="Establecimientos",
            range=[0, totals.iloc[0] * 1.3],  # lugar para la nota de la primera barra
        ),
        yaxis=dict(showgrid=False, color="#a1a1aa", title=None),
    )
    fig.update_traces(
        hovertemplate="<b>%{y}</b><br>%{fullData.name}: %{x}<extra></extra>",
    )

    # Nota sobre la barra más larga: qué parte del total representa.
    top_pct = totals.iloc[0] / totals.sum() * 100
    fig.add_annotation(
        x=totals.iloc[0], y=order[0], text=f"<b>{fmt(top_pct)}%</b> del total",
        showarrow=False, xanchor="left", xshift=8, font=dict(color="#e4e4e7"),
    )
    return fig


def build_sector_donut_chart(df_centers):
    df = _with_gestion(df_centers)
    counts = df["Gestión"].value_counts().reindex(GESTIONES).reset_index()
    counts.columns = ["Gestión", "Cantidad"]

    fig = go.Figure(go.Pie(
        labels=counts["Gestión"],
        values=counts["Cantidad"],
        hole=0.58,
        sort=False,
        marker=dict(
            colors=[SECTOR_COLORS[g] for g in counts["Gestión"]],
            line=dict(color="#0c0c0e", width=2),
        ),
        textinfo="percent+label",
        textposition="inside",
        textfont=dict(size=14, color=[SECTOR_TEXT_COLORS[g] for g in counts["Gestión"]]),
        hovertemplate="<b>%{label}</b><br>%{value} establecimientos<extra></extra>",
    ))
    fig.update_layout(**_LAYOUT_BASE, height=400, showlegend=False)
    return fig


def build_financing_breakdown_chart(df_centers):
    df = _with_gestion(df_centers)
    counts = (
        df.groupby(["origen_financiamiento", "Gestión"]).size()
        .rename("Cantidad").reset_index()
        .rename(columns={"origen_financiamiento": "Origen"})
        .sort_values("Cantidad", ascending=True)
    )

    fig = px.bar(
        counts,
        y="Origen",
        x="Cantidad",
        color="Gestión",
        orientation="h",
        text="Cantidad",
        color_discrete_map=SECTOR_COLORS,
        category_orders={"Gestión": GESTIONES},
    )
    fig.update_layout(
        **_LAYOUT_BASE,
        height=520,
        legend=dict(orientation="h", title=None, x=0, y=1.06),
        # Margen a la derecha para que entre la etiqueta de la barra más larga.
        xaxis=dict(
            showgrid=True, gridcolor=_GRID, color="#71717a", title="Establecimientos",
            range=[0, counts["Cantidad"].max() * 1.18], separatethousands=True,
        ),
        yaxis=dict(showgrid=False, color="#a1a1aa", title=None, categoryorder="total ascending"),
    )
    fig.update_traces(
        texttemplate="%{x:,}",
        textposition="outside",
        textfont=dict(color="#a1a1aa"),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x} establecimientos<extra></extra>",
    )
    return fig


def build_centers_per_capita_chart(df_centers, population_data):
    counts = df_centers["departamento_nombre"].str.upper().value_counts().to_dict()

    data = []
    for dept, pop in population_data.items():
        count = counts.get(dept.upper(), 0)
        rate = (count / pop) * 10000
        data.append({"Departamento": dept, "Tasa": round(rate, 2)})

    df_rate = pd.DataFrame(data).sort_values(by="Tasa", ascending=True)

    fig = go.Figure()

    for _, row in df_rate.iterrows():
        fig.add_shape(
            type="line",
            x0=0,
            x1=row["Tasa"],
            y0=row["Departamento"],
            y1=row["Departamento"],
            line=dict(color="#3f3f63", width=2),
        )

    fig.add_trace(go.Scatter(
        x=df_rate["Tasa"],
        y=df_rate["Departamento"],
        mode="markers",
        marker=dict(color=_NEUTRAL, size=11, line=dict(color="#0c0c0e", width=1)),
        hovertemplate="<b>%{y}</b>: %{x:.1f} establecimientos cada 10.000 hab.<extra></extra>",
    ))

    fig.update_layout(
        **_LAYOUT_BASE,
        height=520,
        xaxis=dict(
            showgrid=True,
            gridcolor=_GRID,
            color="#71717a",
            title="Establecimientos cada 10.000 habitantes",
            zeroline=True,
            zerolinecolor=_GRID,
        ),
        yaxis=dict(showgrid=False, color="#a1a1aa"),
        showlegend=False,
    )

    # Línea de referencia: el promedio de toda la provincia.
    provincial = len(df_centers) / sum(population_data.values()) * 10000
    fig.add_vline(
        x=provincial, line_dash="dot", line_color="#a1a1aa", line_width=1,
        annotation_text=f"Promedio provincial: {fmt(provincial)}",
        annotation_position="bottom right",
        annotation_font_color="#a1a1aa",
    )
    return fig

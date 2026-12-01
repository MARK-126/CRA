"""Cálculos del análisis. Los usan el mapa, los gráficos y el diagnóstico,
así todas las secciones muestran los mismos números."""

import geopandas as gpd

from src.sectors import PUBLIC, gestion

GRAN_MENDOZA = [
    "Capital", "Godoy Cruz", "Guaymallén", "Las Heras", "Luján de Cuyo", "Maipú",
]

# UTM 19S: proyección en metros adecuada para Mendoza (áreas y radios).
METRIC_CRS = "EPSG:32719"


def department_stats(df_centers, gdf_deps, population_data):
    """Una fila por departamento: establecimientos, población, tasa y superficie."""
    deps = gdf_deps[["nombre", "geometry"]].copy()
    counts = df_centers["departamento_nombre"].value_counts()

    deps["establecimientos"] = deps["nombre"].map(counts).fillna(0).astype(int)
    deps["poblacion"] = deps["nombre"].map(population_data)
    deps["tasa"] = deps["establecimientos"] / deps["poblacion"] * 10_000
    deps["area_km2"] = deps.to_crs(METRIC_CRS).area / 1_000_000

    # Un departamento sin establecimientos no tiene "km² por establecimiento".
    con_establecimientos = deps["establecimientos"].where(deps["establecimientos"] > 0)
    deps["km2_por_establecimiento"] = deps["area_km2"] / con_establecimientos
    return deps


def coverage_polygon(df_centers, radius_km):
    """Área a menos de `radius_km` de algún establecimiento, en METRIC_CRS."""
    points = gpd.GeoSeries(
        gpd.points_from_xy(df_centers["longitud"], df_centers["latitud"]), crs="EPSG:4326"
    ).to_crs(METRIC_CRS)
    return points.buffer(radius_km * 1000).union_all()


def coverage_percent(coverage, gdf_deps):
    """Qué porcentaje de la superficie de `gdf_deps` cae dentro de `coverage`."""
    deps = gdf_deps.to_crs(METRIC_CRS)
    covered_area = deps.geometry.intersection(coverage).area.sum()
    return covered_area / deps.area.sum() * 100


def compute_diagnosis(df_centers, gdf_deps, population_data, buffer_km=5.0):
    """Todas las cifras que citan la portada, los títulos y las conclusiones."""
    df = df_centers.copy()
    df["publica"] = df["origen_financiamiento"].apply(gestion) == PUBLIC
    privada = ~df["publica"]
    en_gm = df["departamento_nombre"].isin(GRAN_MENDOZA)

    deps = department_stats(df_centers, gdf_deps, population_data)
    deps_gm = deps[deps["nombre"].isin(GRAN_MENDOZA)]

    coverage = coverage_polygon(df_centers, buffer_km)
    deps["cobertura"] = [
        coverage_percent(coverage, deps[deps["nombre"] == nombre]) for nombre in deps["nombre"]
    ]

    por_tasa = deps.sort_values("tasa", ascending=False).reset_index(drop=True)
    por_cantidad = deps.sort_values("establecimientos", ascending=False).reset_index(drop=True)
    por_superficie = deps.sort_values("km2_por_establecimiento", ascending=False)
    remoto = por_superficie.iloc[0]

    origenes = df["origen_financiamiento"].value_counts()
    total = len(df)
    tasa_provincial = total / sum(population_data.values()) * 10_000

    return {
        "buffer_km": buffer_km,
        "total": total,
        # Concentración
        "gm_pct_area": deps_gm["area_km2"].sum() / deps["area_km2"].sum() * 100,
        "gm_pct_pob": deps_gm["poblacion"].sum() / deps["poblacion"].sum() * 100,
        "gm_pct_est": en_gm.mean() * 100,
        "top_n_name": por_cantidad.loc[0, "nombre"],
        "top_n_pct": por_cantidad.loc[0, "establecimientos"] / total * 100,
        "top_tasa_name": por_tasa.loc[0, "nombre"],
        "top_tasa_n": int(por_tasa.loc[0, "establecimientos"]),
        "top_tasa": por_tasa.loc[0, "tasa"],
        "second_tasa_name": por_tasa.loc[1, "nombre"],
        "second_tasa": por_tasa.loc[1, "tasa"],
        "lowest_name": por_tasa.iloc[-1]["nombre"],
        "lowest_tasa": por_tasa.iloc[-1]["tasa"],
        "tasa_provincial": tasa_provincial,
        # Cobertura territorial
        "remote_name": remoto["nombre"],
        "remote_tasa": remoto["tasa"],
        "remote_rank": por_tasa["nombre"].tolist().index(remoto["nombre"]) + 1,
        "remote_km2": remoto["km2_por_establecimiento"],
        "remote_cobertura": remoto["cobertura"],
        "most_remote_names": por_superficie["nombre"].head(4).tolist(),
        "prov_cobertura": coverage_percent(coverage, deps),
        # Gestión
        "pct_privada": privada.mean() * 100,
        "pct_privada_en_gm": (en_gm & privada).sum() / privada.sum() * 100,
        "pct_publica_gm": df.loc[en_gm, "publica"].mean() * 100,
        "pct_publica_resto": df.loc[~en_gm, "publica"].mean() * 100,
        "top2_origenes": origenes.index[:2].tolist(),
        "top2_origenes_pct": origenes.iloc[:2].sum() / total * 100,
    }

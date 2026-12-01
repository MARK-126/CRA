"""Carga los datos ya procesados por notebooks/preparar_datos.ipynb."""

import geopandas as gpd
import pandas as pd

# Páginas donde se publica cada fuente, para citarlas en la app.
DATA_SOURCES = {
    "REFES": "https://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55",
    "GeoRef": "https://datosgobar.github.io/georef-ar-api/",
    "INDEC · Censo 2022": "https://censo.gob.ar/index.php/datos_definitivos_mendoza/",
    "Datos Abiertos Argentina": "https://datos.gob.ar/",
}


def cargar_establecimientos():
    """Un establecimiento por fila, con su departamento, gestión y coordenadas."""
    return pd.read_csv("data/establecimientos.csv")


def cargar_departamentos():
    """Los 18 departamentos de Mendoza con su forma, para dibujarlos en el mapa."""
    return gpd.read_file("data/departamentos.geojson")


def cargar_resumen():
    """Un departamento por fila: cantidad, población, tasa, superficie y cobertura."""
    return pd.read_csv("data/resumen_departamentos.csv")

# Documentación Técnica del Proyecto: Salud Mendoza (CRA)

## Arquitectura, datos y decisiones de diseño

Este documento explica cómo está armada la aplicación **Salud Mendoza**: de dónde salen los datos, cómo se procesan, cómo se muestran y por qué se tomó cada decisión. Está pensado para quien necesite entender, revisar o mantener el código.

---

## 1. Arquitectura general

El proyecto está dividido en **dos etapas independientes**:

1. **Preparación de datos (una sola vez):** el notebook `notebooks/preparar_datos.ipynb` lee los datos originales, los limpia, calcula superficies y coberturas, y guarda los resultados en `data/`.
2. **Visualización (cada vez que alguien abre la app):** `app.py` lee los archivos ya procesados de `data/` y los muestra con Streamlit, Plotly y Folium.

```text
data/raw/  →  notebooks/preparar_datos.ipynb  →  data/*.csv, data/*.geojson  →  app.py
```

**¿Por qué separar en dos etapas?**

- **La app queda simple.** Todo el trabajo pesado (geometría, proyecciones, coberturas) vive en el notebook, donde cada paso está explicado. La app solo filtra tablas y dibuja.
- **La app no depende de internet.** No llama a ninguna API al arrancar: si una fuente oficial está caída, la app sigue funcionando.
- **Docker no necesita Jupyter.** Los datos procesados están commiteados en el repositorio, así que la imagen de Docker solo necesita leerlos.

### Flujo de una visita a la app

Streamlit vuelve a ejecutar `app.py` completo cada vez que el usuario interactúa con un filtro, un botón o una pestaña. Los datos se leen del disco una sola vez y después quedan en memoria:

```mermaid
sequenceDiagram
    autonumber
    actor Usuario
    participant UI as Navegador (Streamlit)
    participant App as app.py
    participant Cache as @st.cache_data
    participant Disco as data/ (archivos procesados)

    Usuario->>UI: Abre la app o cambia un filtro
    UI->>App: Streamlit re-ejecuta el script
    App->>Cache: cargar_datos()
    alt Primera ejecución
        Cache->>Disco: Lee los 3 archivos de data/
        Disco-->>Cache: DataFrames y GeoDataFrame
    end
    Cache-->>App: Datos en memoria
    App->>App: Filtra filas según los filtros elegidos
    App->>App: Arma el mapa (Folium) y los gráficos (Plotly)
    App->>UI: Envía los componentes al navegador
    UI->>Usuario: Muestra la página
```

---

## 2. Datos

### 2.1 Datos originales (`data/raw/`)

| Archivo | Fuente | Contenido |
| --- | --- | --- |
| `refes_mendoza.csv` | REFES, Ministerio de Salud | Establecimientos de salud de Mendoza (el padrón nacional, ya filtrado por provincia) |
| `departamentos_georef.geojson` | API GeoRef, Datos Argentina | Límites de departamentos. **Trae todo el país** (529 departamentos), aunque la URL pide Mendoza |
| `poblacion_censo_2022.csv` | Censo 2022, INDEC | Población de los 18 departamentos, cargada a mano desde los resultados definitivos de Mendoza |

### 2.2 Datos procesados (`data/`): lo único que lee la app

| Archivo | Una fila por… | Columnas |
| --- | --- | --- |
| `establecimientos.csv` | Establecimiento (2.385) | `establecimiento_nombre`, `departamento`, `gestion`, `origen_financiamiento`, `tipologia_nombre`, `domicilio`, `latitud`, `longitud` |
| `departamentos.geojson` | Departamento de Mendoza (18) | `departamento`, `geometry` |
| `resumen_departamentos.csv` | Departamento de Mendoza (18) | `departamento`, `establecimientos`, `publicos`, `poblacion`, `tasa_10k`, `area_km2`, `km2_por_establecimiento`, `cobertura_5km` |

La columna `departamento` tiene el mismo formato en los tres archivos (por ejemplo `"Luján de Cuyo"`). Eso permite cruzarlos sin transformaciones en la app.

---

## 3. Preparación de datos (`notebooks/preparar_datos.ipynb`)

El notebook tiene cinco secciones. Cada una empieza con una celda de texto que explica qué hace y por qué.

### 3.1 Descarga

Solo descarga un archivo si no existe en `data/raw/`. Así el notebook se puede volver a correr sin bajar todo de nuevo.

```python
ruta_refes = f"{CARPETA_RAW}/refes_mendoza.csv"
if not os.path.exists(ruta_refes):
    refes = pd.read_csv(URL_REFES, low_memory=False)
    refes = refes[refes["provincia_nombre"].str.lower() == "mendoza"]
    refes.to_csv(ruta_refes, index=False)
```

El CSV nacional de REFES es grande; al filtrar por Mendoza queda en unos 570 KB.

### 3.2 Limpieza de establecimientos

**Coordenadas.** Se convierten a número y se descartan los registros sin ubicación, porque Folium necesita latitud y longitud numéricas para cada punto:

```python
establecimientos["latitud"] = pd.to_numeric(establecimientos["latitud"], errors="coerce")
establecimientos["longitud"] = pd.to_numeric(establecimientos["longitud"], errors="coerce")
establecimientos = establecimientos.dropna(subset=["latitud", "longitud"])
```

`errors="coerce"` convierte los valores inválidos en `NaN` en lugar de cortar la ejecución con un error.

**Nombres de departamento.** REFES los trae en mayúsculas y a veces con espacios de más (`"LA PAZ "`), mientras que el Censo y GeoRef usan `"La Paz"`. Sin esta corrección, La Paz aparecía con cero establecimientos en el gráfico per cápita:

```python
establecimientos["departamento"] = establecimientos["departamento_nombre"].str.strip().str.title()
establecimientos["departamento"] = establecimientos["departamento"].replace(
    {"Luján De Cuyo": "Luján de Cuyo"}
)
```

**Gestión pública o privada.** REFES tiene 12 orígenes de financiamiento. Se agrupan en dos categorías: los estatales cuentan como gestión pública y todo lo demás (privado, obras sociales, mutuales, mixta, otros) como privada.

```python
SECTORES_PUBLICOS = [
    "Provincial",
    "Municipal",
    "FFAA/Seguridad",
    "Servicio Penitenciario Provincial",
    "Servicio Penitenciario Federal",
    "Universitario público",
]

establecimientos["gestion"] = "Privada"
es_publico = establecimientos["origen_financiamiento"].isin(SECTORES_PUBLICOS)
establecimientos.loc[es_publico, "gestion"] = "Pública"
```

### 3.3 Departamentos

Se filtran los 18 departamentos de Mendoza. La columna `provincia` de GeoRef contiene un diccionario (por ejemplo `{"id": "50", "nombre": "Mendoza"}`), por eso se extrae el nombre con `apply`:

```python
departamentos["provincia_nombre"] = departamentos["provincia"].apply(lambda p: p["nombre"])
departamentos = departamentos[departamentos["provincia_nombre"] == "Mendoza"]
```

### 3.4 Resumen por departamento

**Conteos y tasa por habitante.** Se cuentan establecimientos (totales y públicos) por departamento, se cruza con la población y se calcula la tasa cada 10.000 habitantes.

**Superficie.** Las coordenadas están en grados, y con grados no se pueden medir km². Por eso se pasa a una **proyección en metros**: UTM zona 19 Sur (`EPSG:32719`), la que corresponde a Mendoza.

```python
departamentos_en_metros = departamentos.to_crs("EPSG:32719")
departamentos_en_metros["area_km2"] = departamentos_en_metros.area / 1_000_000
```

**Cobertura a 5 km.** Mide qué porcentaje de cada departamento queda a menos de 5 km de algún establecimiento:

```python
circulos = puntos.buffer(5000)  # 5 km = 5000 metros
zona_cubierta = circulos.union_all()

area_cubierta_km2 = departamentos_en_metros.intersection(zona_cubierta).area / 1_000_000
departamentos_en_metros["cobertura_5km"] = area_cubierta_km2 / departamentos_en_metros["area_km2"] * 100
```

1. `buffer(5000)` dibuja un círculo de 5 km alrededor de cada establecimiento.
2. `union_all()` junta todos los círculos en una sola figura, para no contar dos veces las zonas donde se superponen.
3. `intersection` recorta esa figura con cada departamento, y se compara su área con la del departamento.

### 3.5 Cifras para las conclusiones

Las últimas celdas imprimen todas las cifras que cita la app: participación del Gran Mendoza en territorio, población y establecimientos; cobertura provincial; porcentajes de gestión; los dos orígenes de financiamiento principales; y los rankings por tasa y por superficie.

**Estas cifras están escritas a mano en `app.py`.** Si se vuelve a correr el notebook y cambian, hay que actualizarlas ahí (ver sección 8).

---

## 4. Sistema visual (`.streamlit/config.toml`)

Toda la identidad visual se define en el tema de Streamlit. **No hay CSS, HTML ni JavaScript dentro del código Python.** Así el código es más fácil de leer y no se rompe cuando Streamlit cambia su estructura interna entre versiones.

### Paleta

| Rol | Hex | Dónde se define |
| --- | --- | --- |
| Fondo principal | `#0c0c0e` | `backgroundColor` |
| Fondo de la barra lateral | `#111114` | `[theme.sidebar] backgroundColor` |
| Fondo de controles | `#18181b` | `secondaryBackgroundColor` |
| Texto | `#e4e4e7` | `textColor` |
| Bordes | `#27272a` | `borderColor` |
| Acento (botones, pestañas, slider) | `#6366f1` | `primaryColor` |
| **Gestión pública** | `#6366f1` (índigo) | `src/sectors.py` y `violetTextColor` |
| **Gestión privada** | `#f59e0b` (ámbar) | `src/sectors.py` y `orangeTextColor` |
| Cobertura territorial | `#2dd4bf` (verde agua) | `greenTextColor` |

### Colores con significado fijo

Índigo siempre significa **pública** y ámbar siempre significa **privada**, en el mapa, en los gráficos y en los textos. Los colores están en un solo lugar:

```python
# src/sectors.py
COLORES_GESTION = {
    "Pública": "#6366f1",
    "Privada": "#f59e0b",
}
```

Para los textos de la app se usa la sintaxis de colores de Streamlit (`:violet[...]`, `:orange[...]`, `:green[...]`). Esos colores se ajustan en `config.toml` para que coincidan con los del mapa:

```toml
violetTextColor = "#6366f1"
orangeTextColor = "#f59e0b"
greenTextColor = "#2dd4bf"
```

---

## 5. Gráficos (`src/charts.py`)

Los cuatro gráficos usan **Plotly Express**. Todos pasan por `aplicar_estilo()`, que pone fondo transparente, texto gris, la leyenda arriba y el formato de números en español:

```python
def aplicar_estilo(fig, alto):
    fig.update_layout(
        height=alto,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#a1a1aa",
        separators=",.",
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    return fig
```

`separators=",."` hace que Plotly muestre coma decimal y punto de miles (`22,1%`, `1.500`).

| Función | Gráfico | Decisiones |
| --- | --- | --- |
| `grafico_por_departamento` | Barras horizontales apiladas por gestión | Horizontales porque los nombres de departamento son largos. `categoryorder="total ascending"` deja el más grande arriba |
| `grafico_gestion` | Dona pública vs. privada | Etiquetas afuera de la dona, que se leen mejor sobre el fondo oscuro que encima del ámbar |
| `grafico_financiamiento` | Barras por origen de financiamiento, coloreadas por gestión | Sin leyenda porque la columna es angosta. Los colores se explican en el subtítulo |
| `grafico_tasa` | Establecimientos cada 10.000 habitantes | Línea punteada en el promedio provincial (12,0) como referencia |

En `app.py`, cada gráfico tiene un **título que dice la conclusión** (por ejemplo, *"Capital concentra el 28,7% de los establecimientos de la provincia"*) y debajo un subtítulo que dice qué muestra el gráfico. La barra de herramientas de Plotly está oculta (`PLOTLY_CONFIG`) porque en una presentación distrae.

---

## 6. Mapa (`src/map_builder.py`)

Todo el mapa se arma en una función, `crear_mapa()`.

### 6.1 Mapa base

```python
mapa = folium.Map(location=[-34.6, -68.5], zoom_start=7, tiles="Esri.WorldGrayCanvas")
```

Se usa el mapa gris claro de Esri por dos razones:

- **Es gratis y no pide clave.** Los mapas oscuros gratuitos que usa Folium (Carto, Stadia, Jawg, MapTiler) ahora exigen una clave de API. Sin ella muestran una marca de agua.
- **La leyenda de `folium.Choropleth` se lee bien.** Esa leyenda tiene texto negro, que sobre un mapa oscuro resultaba ilegible.

### 6.2 Departamentos coloreados (mapa coroplético)

El usuario elige con qué métrica colorear: **superficie por establecimiento** (por defecto) o **establecimientos cada 10.000 habitantes**. Los valores vienen de `resumen_departamentos.csv`.

```python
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
```

- `key_on` le dice a Folium qué propiedad del GeoJSON cruzar con la columna `departamento` de la tabla.
- `bins=5` divide el rango de valores en cinco tramos iguales, y cada tramo tiene un color. Un color más intenso indica un valor más alto.
- Con menos de dos departamentos visibles no hay nada que comparar, así que se dibujan solo los contornos.

### 6.3 Establecimientos

Cada establecimiento es un `CircleMarker` con el color de su gestión y un popup con nombre, tipo, gestión y dirección. Los puntos se agrupan con `MarkerCluster`: con 2.385 establecimientos, dibujarlos todos sueltos haría el mapa ilegible y lento. Al acercarse, los grupos se separan en puntos individuales.

### 6.4 Radio de cobertura

Si el usuario mueve el control "Radio de cobertura", se dibuja un círculo semitransparente de ese radio alrededor de cada establecimiento:

```python
if radio_km > 0:
    folium.Circle(
        location=[fila["latitud"], fila["longitud"]],
        radius=radio_km * 1000,
        ...
    ).add_to(mapa)
```

Folium mide el radio en metros, por eso se multiplica por 1000. Las zonas que quedan sin círculos son las que están lejos de cualquier establecimiento.

---

## 7. La app (`app.py`)

### 7.1 Carga de datos

```python
@st.cache_data
def cargar_datos():
    return cargar_establecimientos(), cargar_departamentos(), cargar_resumen()
```

`@st.cache_data` guarda el resultado en memoria la primera vez. Como Streamlit re-ejecuta el script con cada interacción, sin caché leería los archivos del disco en cada clic.

Si faltan los archivos procesados, la app muestra un mensaje que indica ejecutar el notebook, en lugar de un error técnico.

### 7.2 Secciones

| Sección | Contenido |
| --- | --- |
| **Inicio** | Tres tarjetas con los hallazgos principales (`st.container(border=True)`), y botones a las fuentes de datos (`st.link_button`, que abren en otra pestaña) |
| **Mapa e Interactividad** | Filtros en la barra lateral, tres cifras que cambian con los filtros (`st.metric`), selector de métrica para colorear (`st.segmented_control`), el mapa y la tabla de establecimientos |
| **Estadísticas y Conclusiones** | Pestaña de gráficos, con títulos que dicen la conclusión, y pestaña de diagnóstico y propuestas de políticas públicas |

### 7.3 Filtros

Los tres filtros funcionan igual: **sin selección se muestra todo**. Se aplican uno detrás de otro:

```python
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
```

El filtro de departamento también recorta los polígonos y el resumen, para que el mapa muestre solo los departamentos elegidos.

### 7.4 Formato de números

`src/formatting.py` tiene dos funciones para escribir números como en español: `fmt(22.14)` devuelve `"22,1"` y `fmt_int(2385)` devuelve `"2.385"`.

---

## 8. Mantenimiento: cómo actualizar los datos

Solo hace falta si cambian las fuentes (por ejemplo, una versión nueva del padrón REFES):

1. Borrar el archivo correspondiente de `data/raw/` para que el notebook lo vuelva a descargar. Si cambió la URL de REFES, actualizar `URL_REFES` en el notebook.
2. Ejecutar todas las celdas de `notebooks/preparar_datos.ipynb`. Hace falta `ipykernel` (`pip install ipykernel`).
3. Revisar la sección *"Cifras para las conclusiones"*. Si cambiaron, actualizar los textos de `app.py`: las tarjetas de Inicio, los títulos de los gráficos y el diagnóstico.
4. Commitear los archivos nuevos de `data/`.

---

## 9. Limitaciones conocidas

- **"Establecimiento" no es lo mismo que "centro de atención".** El padrón REFES incluye laboratorios, residencias para personas mayores, ópticas y centros de diagnóstico. Las tasas cuentan todos.
- **La cobertura usa distancia en línea recta.** Los 5 km no consideran rutas, montañas ni tiempos de viaje, así que la accesibilidad real en zonas rurales probablemente es menor.
- **Las conclusiones son texto fijo.** No se actualizan solas si cambian los datos (ver sección 8).
- **El coloreo de departamentos no responde a los filtros de gestión o tipo.** Se calcula con todos los establecimientos; solo el filtro de departamento cambia qué se muestra.
- **Clasificación pública/privada.** Obras sociales, mutuales, gestión mixta y "Otros" cuentan como privados. Es una decisión de análisis que afecta los porcentajes de gestión.
- **Radio de cobertura en el mapa.** Se dibuja un círculo por establecimiento. Con todos los establecimientos visibles y un radio grande, el mapa tarda un poco más en cargar.

---

## 10. Docker

### 10.1 Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

- **`requirements.txt` se copia antes que el resto del código.** Si solo cambia el código, Docker reutiliza la capa con las dependencias ya instaladas y no vuelve a instalar pandas, geopandas, etc.
- **`HEALTHCHECK`** consulta periódicamente si Streamlit responde. Si deja de responder, el contenedor pasa a estado `unhealthy`.

### 10.2 `.dockerignore`

```text
venv/
.git/
__pycache__/
*.pyc
notebooks/
data/raw/
*.pdf
```

Evita copiar a la imagen lo que la app no usa. Sin este archivo, `COPY . .` copiaba también el entorno virtual local (cientos de MB). La imagen **no incluye el notebook ni los datos crudos**: solo `app.py`, `src/`, `.streamlit/` y los datos procesados de `data/`.

### 10.3 `docker-compose.yml`

```yaml
version: '3.8'

services:
  streamlit-app:
    build: .
    ports:
      - "8501:8501"
    volumes:
      - .:/app
    environment:
      - PYTHONUNBUFFERED=1
```

- **`volumes: .:/app`** monta la carpeta del proyecto dentro del contenedor, así los cambios en el código se ven sin reconstruir la imagen. Streamlit detecta cambios en `app.py`, pero los cambios en `src/`, en `data/` o en `config.toml` necesitan reiniciar el contenedor (`docker-compose restart`), porque los módulos importados y los datos en caché quedan en memoria.
- **`PYTHONUNBUFFERED=1`** hace que los mensajes y errores de Python aparezcan al instante en `docker logs`.
- **`--build`** (en `docker-compose up --build`) solo hace falta la primera vez o cuando cambian el `Dockerfile` o `requirements.txt`.

### 10.4 Dependencias (`requirements.txt`)

| Paquete | Para qué se usa |
| --- | --- |
| `streamlit` | Interfaz web |
| `streamlit-folium` | Mostrar el mapa de Folium dentro de Streamlit |
| `folium` | Mapa interactivo |
| `plotly` | Gráficos |
| `pandas` | Tablas |
| `geopandas`, `shapely` | Leer el GeoJSON de departamentos y, en el notebook, calcular superficies y coberturas |
| `requests`, `openpyxl` | Actualmente sin uso: quedaron de una versión anterior |

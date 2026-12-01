# 🏥 Estudio de Centros de Salud en la Provincia de Mendoza
## Proyecto Integrador - materia: *Comunicación de Resultados Analíticos*

Este proyecto consiste en una aplicación web interactiva desarrollada con **Streamlit**, **GeoPandas** y **Folium** para el análisis geoespacial y estadístico de los efectores de salud en la provincia de Mendoza, Argentina.

---

## 📋 Alineación con las Consignas del Proyecto (`parcial.pdf`)

A continuación se detalla cómo el proyecto implementa cada uno de los requerimientos de la consigna:

1. **Buscar un dataset real y analizar datos:**
   - **Efectores de salud:** Se consumen datos del **Registro Federal de Establecimientos de Salud (REFES)** actualizados a nivel nacional, filtrando específicamente los correspondientes a la provincia de Mendoza.
   - **Límites geográficos:** Se utilizan los límites departamentales provistos por la **Dirección Nacional de Datos Abiertos (Georef API)**.
   - **Datos demográficos:** Se incorporan los datos definitivos de población del **Censo Nacional 2022** para cada uno de los 18 departamentos de Mendoza.

2. **Mostrar la ubicación de hospitales, centros de salud y su distribución territorial:**
   - La aplicación categoriza los establecimientos según su tipología (Hospitales, Centros de Salud, CAPS, etc.) e integra sus coordenadas exactas (latitud y longitud) en un mapa georreferenciado.

3. **Mapa Interactivo:**
   - Implementado en la sección **"Mapa e Interactividad"** usando **Folium**. Permite:
     - Filtrar dinámicamente por uno o más departamentos.
     - Filtrar por gestión (pública o privada).
     - Filtrar por tipología del establecimiento.
     - **Área de influencia (Buffer):** Deslizador dinámico que permite proyectar un radio de cobertura (de 0 a 10 km) alrededor de cada centro para evaluar la accesibilidad y los desiertos de cobertura.
     - **Colorear departamentos** (mapa coroplético) por superficie por establecimiento o por establecimientos cada 10.000 habitantes.
     - Agrupamiento (*Marker Clustering*) para facilitar la navegación visual cuando hay alta densidad de efectores.

4. **Gráficos de cantidad y análisis por departamento:**
   - Implementado en la sección **"Estadísticas y Conclusiones"** usando **Plotly Express**. Cada gráfico tiene un título que resume su conclusión:
     - *Cantidad absoluta:* barras horizontales por departamento, separadas en gestión pública y privada.
     - *Distribución por gestión:* gráfico de dona con el porcentaje de establecimientos públicos y privados.
     - *Desglose por financiamiento:* barras horizontales por origen de financiamiento.
     - *Tasa per cápita:* establecimientos cada 10.000 habitantes (Censo 2022), con una línea en el promedio provincial.

5. **Conclusiones y Recomendaciones:**
   - La aplicación presenta un diagnóstico sobre la concentración de recursos en el Gran Mendoza, los desiertos de cobertura en áreas rurales (Malargüe, La Paz, Santa Rosa y San Carlos) y el peso del sector privado, y propone tres políticas públicas basadas en los resultados (unidades sanitarias móviles, optimización del transporte sanitario y telemedicina rural). Todas las cifras se calculan en el notebook `notebooks/preparar_datos.ipynb`.

---

## 🛠️ Estructura del Código

La arquitectura del proyecto está organizada de manera modular para garantizar la escalabilidad y limpieza del código:

```text
CRA/
│
├── .streamlit/
│   └── config.toml         # Tema oscuro y colores de la app.
│
├── notebooks/
│   └── preparar_datos.ipynb  # Descarga, limpia y resume los datos (se corre una vez).
│
├── data/
│   ├── raw/                  # Datos originales, tal como vienen de las fuentes.
│   │   ├── refes_mendoza.csv
│   │   ├── departamentos_georef.geojson
│   │   └── poblacion_censo_2022.csv
│   ├── establecimientos.csv        # Generados por el notebook: es lo único
│   ├── departamentos.geojson       # que lee la app (y Docker).
│   └── resumen_departamentos.csv
│
├── src/
│   ├── charts.py           # Gráficos con Plotly Express.
│   ├── data_loader.py      # Lee los datos procesados de data/.
│   ├── formatting.py       # Números con coma decimal y punto de miles.
│   ├── map_builder.py      # Mapa de Folium.
│   └── sectors.py          # Colores de gestión pública y privada.
│
├── app.py                  # Punto de entrada de Streamlit (interfaz y navegación).
├── Dockerfile              # Imagen de Docker de la app.
├── .dockerignore           # Lo que Docker no copia (venv, notebooks, datos crudos).
├── docker-compose.yml      # Levanta la app con un solo comando.
├── parcial.pdf             # Consigna del proyecto.
└── requirements.txt        # Dependencias de Python.
```

### ¿Cómo fluyen los datos?

```text
data/raw/  →  notebooks/preparar_datos.ipynb  →  data/*.csv, data/*.geojson  →  app.py
```

El notebook hace todo el trabajo pesado (limpieza, superficies, cobertura a 5 km) y guarda
los resultados en `data/`. La app solo lee esos archivos y los muestra. Por eso **Docker no
necesita Jupyter**: los datos procesados ya están en el repositorio.

---

## 🚀 Cómo Ejecutar el Proyecto

Tienes dos alternativas para poner en marcha la aplicación en tu entorno local:

### Opción 1: Usando Docker (Recomendado)

Si cuentas con Docker y Docker Compose instalados, puedes ejecutar la aplicación sin configurar un entorno de Python manualmente.

1. Abre una terminal en la raíz del proyecto.
2. Ejecuta el comando:
   ```bash
   docker-compose up --build
   ```
3. Una vez finalizado el proceso de construcción, abre tu navegador e ingresa a:
   [http://localhost:8501](http://localhost:8501)

### Opción 2: Ejecución Manual con Python

Se requiere Python 3.10 o superior instalado en el sistema.

1. Crea un entorno virtual e instálalo:
   ```bash
   python -m venv venv
   ```
2. Activa el entorno virtual:
   - **En Windows (PowerShell):**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **En Linux/macOS:**
     ```bash
     source venv/bin/activate
     ```
3. Instala las dependencias necesarias:
   ```bash
   pip install -r requirements.txt
   ```
4. Ejecuta la aplicación de Streamlit:
   ```bash
   streamlit run app.py
   ```
5. La aplicación se abrirá automáticamente en tu navegador predeterminado (por defecto en `http://localhost:8501`).

### Volver a preparar los datos (opcional)

Solo hace falta si cambian los datos de origen. Con el entorno virtual activado:

1. Instalá el soporte para notebooks: `pip install ipykernel`
2. Abrí `notebooks/preparar_datos.ipynb` (en VS Code o Jupyter) y ejecutá todas las celdas.
3. Si cambiaron las cifras de la sección *"Cifras para las conclusiones"*, actualizalas en `app.py`.
4. Commiteá los archivos nuevos de `data/` para que Docker use la versión actualizada.

---

## 📊 Origen de los Datos (Fuentes Oficiales)

- **Límites Político-Administrativos de Mendoza (Departamentos):** [API de Georef - Argentina.gob.ar](https://apis.datos.gob.ar/georef/api/v2.0/departamentos.geojson?provincia=Mendoza).
- **Establecimientos de Salud (REFES):** [Ministerio de Salud de la Nación - Datos Abiertos](https://datos.salud.gob.ar/dataset/336cf4d9-447a-44c4-8e34-0ba1fc293d55).
- **Población por Departamento:** Datos definitivos del **Censo Nacional de Población, Hogares y Viviendas 2022 (INDEC)**.

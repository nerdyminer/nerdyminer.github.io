# Pillar Collapse (versión para desarrollo y despliegue)

Proyecto de ejemplo de la clase "Desarrollo, herramientas avanzadas y despliegue en
Kedro" de NerdyMiner. Parte de la versión modular de la clase anterior, que entrena y
compara dos clasificadores de daño en pilares, y agrega:

- Un pipeline de inferencia, `inference`, que evalúa pilares nuevos con el bosque
  aleatorio entrenado y escribe un mapa de riesgo en formato GeoJSON.
- Un dataset personalizado, `GeoJSONPointsDataset`, en `src/pillar_collapse/datasets/`.
- Tres grupos de hooks en `src/pillar_collapse/hooks.py`: Tiempos de cada nodo, trazas
  del ciclo de vida de una corrida y registro de los modelos en MLflow.
- Pruebas automáticas con pytest y revisión de estilo con ruff.

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
pip install pytest ruff
```

## Datos y credenciales

Los pilares se leen desde una base de datos SQLite, `data/01_raw/geotechnical.db`, con
una tabla `pillars`. La carpeta `data/` no se versiona. Para crear la base, descargamos
`pillars_data.csv` desde la clase, lo copiamos en `data/01_raw/` y ejecutamos:

```bash
python scripts/create_geotechnical_db.py data/01_raw/pillars_data.csv
```

La conexión se declara en `conf/local/credentials.yml`, que tampoco se versiona.
Creamos ese archivo con el contenido siguiente:

```yaml
geotechnical_db:
  con: ${oc.env:GEOTECHNICAL_DB_CON}
```

y definimos la variable de entorno con la cadena de conexión:

```bash
set GEOTECHNICAL_DB_CON=sqlite:///data/01_raw/geotechnical.db
```

Para la inferencia por lotes, los pilares nuevos se leen desde
`data/01_raw/new_pillars.csv`, con las mismas columnas de la tabla `pillars`, salvo
`collapse_flag`.

## Ejecución

```bash
kedro run                         # Entrenamiento, evaluación y reporte.
kedro run --pipelines inference   # Evaluación de pilares nuevos.
kedro server start                # Servicio HTTP en http://127.0.0.1:8000
```

Cada corrida de entrenamiento registra los modelos en MLflow, en el archivo
`mlflow.db`. Para revisarlos en la interfaz web de MLflow:

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Para usar la configuración de logging del proyecto, definimos antes la variable de entorno
`KEDRO_LOGGING_CONFIG=conf/logging.yml`.

## Desarrollo

```bash
pytest              # Pruebas automáticas.
ruff check .        # Revisión de errores y malas prácticas.
ruff format .       # Formato uniforme del código.
kedro package       # Rueda del paquete y configuración en dist/.
```

## Estructura

- `conf/base/`: Catálogo, parámetros de cada pipeline, valores compartidos y la
  configuración de MLflow.
- `conf/dev/`: Entorno liviano para probar cambios, que sólo declara lo que cambia.
- `scripts/create_geotechnical_db.py`: Crea la base de datos SQLite desde el CSV.
- `src/pillar_collapse/datasets/`: Dataset personalizado para mapas GeoJSON.
- `src/pillar_collapse/hooks.py`: Hooks del proyecto.
- `src/pillar_collapse/pipelines/`: Pipelines `data_processing`, `data_science`,
  `reporting` e `inference`.
- `tests/`: Pruebas de los nodos, de la estructura de los pipelines y del dataset.

# Pillar Collapse (versión modular)

Proyecto de ejemplo de la clase "Configuración, catálogo de datos y pipelines en Kedro"
de NerdyMiner. Entrena dos clasificadores de daño en pilares de un nivel de producción
(una regresión logística y un bosque aleatorio) con un mismo pipeline modular, y los
compara en una tabla de reporte.

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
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

Cada entorno lee sus propias credenciales. Para usar `kedro run --env dev`, creamos
también `conf/dev/credentials.yml`, que en un proyecto real apuntaría a una base de datos
de pruebas.

## Ejecución

```bash
kedro run
kedro run --pipelines training
kedro run --namespaces logistic
kedro run --tags evaluation
kedro run --params split_options.test_size=0.3
kedro run --only-missing-outputs
kedro run --env dev
```

Para usar la configuración de logging del proyecto, definimos antes la variable de entorno
`KEDRO_LOGGING_CONFIG=conf/logging.yml`.

## Estructura

- `conf/base/globals.yml`: Valores compartidos por los demás archivos de configuración.
- `conf/base/catalog.yml`: Catálogo de datos, con plantillas y patrones de datasets.
- `conf/base/parameters_*.yml`: Parámetros de cada pipeline.
- `conf/dev/`: Entorno liviano para probar cambios, que sólo declara lo que cambia.
- `scripts/create_geotechnical_db.py`: Crea la base de datos SQLite desde el CSV.
- `src/pillar_collapse/pipelines/`: Pipelines `data_processing`, `data_science` y
  `reporting`.
- `tests/`: Pruebas unitarias de los nodos y de la estructura de los pipelines.

# Pillar Collapse

Proyecto de ejemplo de la clase "Una introducción a Kedro" de NerdyMiner. Empaqueta un
clasificador que estima la probabilidad de daño por colapso de los pilares de un nivel de
producción explotado por panel caving.

## Instalación

Recomendamos trabajar en un entorno virtual propio del proyecto:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

## Datos

Copiamos el archivo `pillars_data.csv` en `data/01_raw/`. La carpeta `data/` no se
versiona: Cada persona obtiene los datos crudos por su cuenta.

## Ejecución

```bash
kedro run
kedro run --pipelines data_processing
kedro run --pipelines data_science
```

Para usar la configuración de logging del proyecto, definimos antes la variable de entorno
`KEDRO_LOGGING_CONFIG`:

```bash
set KEDRO_LOGGING_CONFIG=conf/logging.yml
```

## Estructura

- `conf/base/`: Configuración compartida (catálogo de datos y parámetros).
- `conf/local/`: Configuración personal y credenciales. No se versiona.
- `data/`: Capas de datos, desde `01_raw` hasta `08_reporting`.
- `src/pillar_collapse/`: Paquete de Python con los pipelines.
- `tests/`: Pruebas unitarias de los nodos.

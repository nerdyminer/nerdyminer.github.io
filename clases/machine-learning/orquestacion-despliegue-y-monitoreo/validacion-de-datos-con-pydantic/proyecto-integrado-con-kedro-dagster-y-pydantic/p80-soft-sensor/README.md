# Sensor virtual de P80: Kedro, Dagster y Pydantic

Proyecto de ejemplo de la clase “Un proyecto integrado con Kedro, Dagster y Pydantic” del
blog NerdyMiner. Estima el P80 de la alimentación a flotación en bloques de dos horas a
partir de las señales del circuito de molienda, y lo calibra con el ensayo diario de
laboratorio.

Cada herramienta cumple un papel:

- **Kedro** empaqueta el proyecto: Catálogo de datos, parámetros y cuatro pipelines
  (`data_validation`, `feature_engineering`, `training` e `inference`).
- **Dagster** orquesta el ciclo: Un asset por etapa, chequeos de calidad y un job semanal.
- **Pydantic** valida en los bordes: Lecturas y ensayos que entran, parámetros de cada
  corrida, estimaciones y ficha del modelo que salen (`src/p80_soft_sensor/contracts.py`).

## Instalación

Con [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Datos

Descargue `grinding_hourly.csv` y `p80_lab_daily.csv` desde la clase y prepare las fuentes:

```bash
uv run python scripts/prepare_data.py grinding_hourly.csv p80_lab_daily.csv
```

## Ejecución con Kedro

```bash
uv run kedro run
uv run kedro run --pipelines data_validation
```

## Ejecución con Dagster

```bash
export DAGSTER_HOME="$(pwd)/dagster_home"
uv run dg launch --job p80_lifecycle_job
uv run dg dev
```

## Pruebas

```bash
uv run pytest
```

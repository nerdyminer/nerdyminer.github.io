# p80-soft-sensor

Sensor virtual del P80 de la alimentación a flotación, orquestado con Dagster.

Esta versión del proyecto agrega particiones diarias, un historizador emulado con SQLite, una
carpeta donde el laboratorio deja sus ensayos, sensores, automatización declarativa, un
componente de chequeos de rango y un job de ops que escribe la ficha del modelo.

## Uso

1. Crear un entorno virtual e instalar el proyecto con sus herramientas de desarrollo:
   `pip install --editable . --group dev`.
2. Preparar las fuentes de datos a partir de los dos CSV del proyecto:
   `python scripts/prepare_data.py grinding_hourly.csv p80_lab_daily.csv`.
3. Copiar `.env.example` como `.env` y fijar `DAGSTER_HOME` en la carpeta `dagster_home`
   (con su ruta completa).
4. Validar las definiciones con `dg check defs`.
5. Cargar el historial de una sola vez:
   `dg launch --assets grinding_hourly,grinding_blocks --partition-range 2016-01-01...2018-07-31`.
6. Levantar la interfaz y el daemon con `dg dev`, abrir http://127.0.0.1:3000 y activar la
   programación y los sensores en la pestaña Automation.
7. Ejecutar las pruebas con `pytest`.

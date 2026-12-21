# p80-soft-sensor

Sensor virtual del P80 de la alimentación a flotación, orquestado con Dagster.

El proyecto lee las señales horarias del circuito de molienda y los ensayos diarios de P80 del
laboratorio, construye variables por bloques de 2 h, ajusta una red elástica a la
granularidad diaria de la etiqueta y estima el P80 en cada bloque de operación.

## Uso

1. Crear un entorno virtual e instalar el proyecto con sus herramientas de desarrollo:
   `pip install --editable . --group dev`.
2. Copiar `grinding_hourly.csv` y `p80_lab_daily.csv` en `data/raw/`.
3. Validar las definiciones con `dg check defs`.
4. Levantar la interfaz con `dg dev` y abrir http://127.0.0.1:3000, o materializar todo desde
   la terminal con `dg launch --job p80_daily_job`.
5. Ejecutar las pruebas con `pytest`.

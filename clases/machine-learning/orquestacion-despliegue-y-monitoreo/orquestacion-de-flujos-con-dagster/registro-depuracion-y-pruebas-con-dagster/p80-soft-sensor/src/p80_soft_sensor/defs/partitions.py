"""Particiones del proyecto: Un día calendario de operación de la planta."""

import dagster as dg

# Cada partición es un día calendario, en la hora local de la planta. La serie histórica
# del proyecto de ejemplo termina el 11 de octubre de 2018, así que fijamos esa frontera.
plant_days = dg.DailyPartitionsDefinition(
    start_date="2016-01-01",
    end_date="2018-10-12",
    timezone="America/Santiago",
)

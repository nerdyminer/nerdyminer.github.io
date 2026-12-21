"""Job y programación diaria del sensor virtual de P80."""

import dagster as dg

# Job que materializa todos los assets del proyecto, con sus chequeos.
p80_daily_job = dg.define_asset_job(
    name="p80_daily_job",
    selection=dg.AssetSelection.all(),
)

# Programación diaria: El día de producción cierra a las 19:00 y el ensayo se registra a las
# 18:00, así que actualizamos el sensor a las 19:30.
p80_daily_schedule = dg.ScheduleDefinition(
    name="p80_daily_schedule",
    job=p80_daily_job,
    cron_schedule="30 19 * * *",
    execution_timezone="America/Santiago",
)

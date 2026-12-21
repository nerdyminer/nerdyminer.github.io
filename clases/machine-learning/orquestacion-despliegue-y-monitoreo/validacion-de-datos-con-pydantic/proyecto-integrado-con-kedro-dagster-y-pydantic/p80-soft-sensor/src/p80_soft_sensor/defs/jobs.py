"""Job del ciclo completo y su programación semanal."""

import dagster as dg

# Job que recorre el ciclo completo: Validación, variables, modelo y estimaciones.
p80_lifecycle_job = dg.define_asset_job(
    name="p80_lifecycle_job",
    selection=dg.AssetSelection.all(),
    description="Valida las fuentes, calcula las variables, entrena el modelo y estima el P80.",
)

# Reentrenamos todos los lunes a las 06:00, hora de la planta.
weekly_lifecycle_schedule = dg.ScheduleDefinition(
    name="weekly_lifecycle_schedule",
    job=p80_lifecycle_job,
    cron_schedule="0 6 * * 1",
    execution_timezone="America/Santiago",
)

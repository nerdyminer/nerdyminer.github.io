"""Jobs y programación diaria del sensor virtual de P80."""

import dagster as dg

# Job de ingesta diaria: Lee un día del historizador y calcula sus bloques. El ejecutor
# multiproceso corre cada paso en su propio proceso.
daily_ingest_job = dg.define_asset_job(
    name="daily_ingest_job",
    selection=dg.AssetSelection.assets("grinding_hourly", "grinding_blocks"),
    executor_def=dg.multiprocess_executor,
)

# Job de los ensayos de laboratorio, que lanza el sensor de archivos.
lab_ingest_job = dg.define_asset_job(
    name="lab_ingest_job",
    selection=dg.AssetSelection.assets("p80_lab_assays"),
)

# Job que ejecuta sólo los chequeos de los ensayos, sin volver a materializarlos. Sirve para
# reevaluar los datos ya cargados después de cambiar un contrato o un umbral.
lab_checks_job = dg.define_asset_job(
    name="lab_checks_job",
    selection=dg.AssetSelection.checks_for_assets("p80_lab_assays"),
)

# Programación construida desde el job particionado: Cada día, a las 00:30, procesamos la
# partición del día calendario que acaba de cerrar.
daily_ingest_schedule = dg.build_schedule_from_partitioned_job(
    daily_ingest_job,
    hour_of_day=0,
    minute_of_hour=30,
)

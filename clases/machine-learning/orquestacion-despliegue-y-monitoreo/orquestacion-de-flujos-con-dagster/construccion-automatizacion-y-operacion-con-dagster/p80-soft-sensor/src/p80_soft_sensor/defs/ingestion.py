"""Assets de ingesta: Las señales del historizador y los ensayos del laboratorio."""

import dagster as dg
import pandas as pd

from p80_soft_sensor.defs.partitions import plant_days
from p80_soft_sensor.defs.resources import HistorianResource, LabLandingResource


@dg.asset(
    group_name="ingestion",
    kinds={"pandas", "sqlite"},
    partitions_def=plant_days,
    backfill_policy=dg.BackfillPolicy.single_run(),
    pool="historian",
)
def grinding_hourly(
    context: dg.AssetExecutionContext,
    historian: HistorianResource,
) -> dict[str, pd.DataFrame]:
    """Señales horarias del circuito de molienda, un día calendario por partición."""
    # Leemos de una sola vez el intervalo que cubren las particiones de la corrida. Las
    # fronteras de la partición vienen en hora local con zona horaria; el historizador
    # guarda la hora local sin ella.
    window = context.partition_time_window
    hourly = historian.read_window(
        window.start.replace(tzinfo=None),
        window.end.replace(tzinfo=None),
    )

    # Repartimos la tabla en un valor por partición.
    day = hourly.index.strftime("%Y-%m-%d")
    values = {key_i: hourly[day == key_i] for key_i in context.partition_keys}
    context.add_output_metadata({"rows": len(hourly)})
    return values


@dg.asset(group_name="ingestion", kinds={"pandas", "csv"})
def p80_lab_assays(lab_landing: LabLandingResource) -> pd.DataFrame:
    """Ensayos diarios de P80 de la alimentación a flotación, tal como llegan del laboratorio."""
    return lab_landing.read_all()

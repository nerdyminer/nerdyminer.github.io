"""Sensores del proyecto: La llegada de ensayos y la actualización del modelo."""

import json

import dagster as dg

from p80_soft_sensor.defs.jobs import lab_ingest_job
from p80_soft_sensor.defs.reporting import model_card_job
from p80_soft_sensor.defs.resources import LabLandingResource


@dg.sensor(job=lab_ingest_job, minimum_interval_seconds=300)
def lab_file_sensor(
    context: dg.SensorEvaluationContext,
    lab_landing: LabLandingResource,
) -> dg.SensorResult | dg.SkipReason:
    """Lanza la ingesta del laboratorio cuando aparecen archivos de ensayos nuevos."""
    # El cursor guarda el nombre del último archivo procesado; los nombres son fechas, así
    # que el orden alfabético es también el orden temporal.
    last_seen = json.loads(context.cursor)["last_file"] if context.cursor else ""
    new_files = [
        path_i.name for path_i in lab_landing.list_files() if path_i.name > last_seen
    ]
    if not new_files:
        return dg.SkipReason("No hay ensayos nuevos en la carpeta del laboratorio.")

    # Pedimos una sola corrida para todos los archivos nuevos; la clave de corrida evita
    # lanzar dos veces la misma.
    return dg.SensorResult(
        run_requests=[dg.RunRequest(run_key=new_files[-1])],
        cursor=json.dumps({"last_file": new_files[-1]}),
    )


@dg.asset_sensor(asset_key=dg.AssetKey("model_evaluation"), job=model_card_job)
def model_card_sensor(
    context: dg.SensorEvaluationContext,
    asset_event: dg.EventLogEntry,
) -> dg.RunRequest:
    """Actualiza la ficha del modelo cada vez que se materializa `model_evaluation`."""
    return dg.RunRequest(run_key=context.cursor)


# Sensor que evalúa las condiciones de automatización declarativa de todos los assets.
automation_sensor = dg.AutomationConditionSensorDefinition(
    name="p80_automation_sensor",
    target=dg.AssetSelection.all(),
)

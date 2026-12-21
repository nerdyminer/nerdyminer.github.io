"""Job de ops que escribe la ficha del modelo vigente."""

import json
from pathlib import Path

import dagster as dg


class ModelCardConfig(dg.Config):
    """Carpeta donde se escribe la ficha del modelo."""

    report_dir: str = "data/reports"


@dg.op
def read_model_metadata(context: dg.OpExecutionContext) -> dict:
    """Lee los metadatos de la última materialización de `p80_model` y de su evaluación."""
    metadata = {}
    for key_i in ["p80_model", "model_evaluation"]:
        event_i = context.instance.get_latest_materialization_event(dg.AssetKey(key_i))
        if event_i is None:
            continue
        materialization_i = event_i.asset_materialization
        # Omitimos la ruta del archivo, que sólo tiene sentido en esta máquina.
        metadata[key_i] = {
            name_j: value_j.value
            for name_j, value_j in materialization_i.metadata.items()
            if name_j != "path"
        }
    return metadata


@dg.op
def write_model_card(
    context: dg.OpExecutionContext,
    config: ModelCardConfig,
    metadata: dict,
) -> None:
    """Escribe la ficha del modelo como un archivo JSON."""
    path = Path(config.report_dir) / "p80_model_card.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    context.log.info(f"Ficha del modelo escrita en {path}.")


@dg.job
def model_card_job():
    """Lee los metadatos del modelo y escribe su ficha."""
    write_model_card(read_model_metadata())

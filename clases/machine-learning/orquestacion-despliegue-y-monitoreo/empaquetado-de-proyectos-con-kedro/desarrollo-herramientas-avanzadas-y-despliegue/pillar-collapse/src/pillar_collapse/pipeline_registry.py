"""Registro de los pipelines del proyecto."""

from __future__ import annotations

from kedro.pipeline import Pipeline

from pillar_collapse.pipelines import (
    data_processing,
    data_science,
    inference,
    reporting,
)


def register_pipelines() -> dict[str, Pipeline]:
    """Registra los pipelines del proyecto.

    Usamos un registro explícito en lugar de find_pipelines(): Cuando pedimos un
    pipeline por su nombre desde la línea de comandos, find_pipelines() sólo carga ese
    pipeline, y los pipelines compuestos (como "training") no encontrarían sus partes.

    Retorna:
        Un diccionario que asocia cada nombre con su pipeline.
    """
    data_processing_pipeline = data_processing.create_pipeline()
    data_science_pipeline = data_science.create_pipeline()
    reporting_pipeline = reporting.create_pipeline()
    inference_pipeline = inference.create_pipeline()

    return {
        "data_processing": data_processing_pipeline,
        "data_science": data_science_pipeline,
        "reporting": reporting_pipeline,
        # Evaluación de pilares nuevos con un modelo ya entrenado. No forma parte del
        # pipeline por defecto: Se ejecuta cuando llegan pilares nuevos.
        "inference": inference_pipeline,
        # Entrenamiento completo, sin el reporte.
        "training": data_processing_pipeline + data_science_pipeline,
        # El pipeline que corre con "kedro run" a secas.
        "__default__": data_processing_pipeline
        + data_science_pipeline
        + reporting_pipeline,
    }

"""Registro de los pipelines del proyecto."""

from kedro.pipeline import Pipeline

from p80_soft_sensor.pipelines import (
    data_validation,
    feature_engineering,
    inference,
    training,
)


def register_pipelines() -> dict[str, Pipeline]:
    """Registra cada etapa con su nombre y el ciclo completo como pipeline por defecto."""
    pipelines = {
        "data_validation": data_validation.create_pipeline(),
        "feature_engineering": feature_engineering.create_pipeline(),
        "training": training.create_pipeline(),
        "inference": inference.create_pipeline(),
    }
    pipelines["__default__"] = sum(pipelines.values())
    return pipelines

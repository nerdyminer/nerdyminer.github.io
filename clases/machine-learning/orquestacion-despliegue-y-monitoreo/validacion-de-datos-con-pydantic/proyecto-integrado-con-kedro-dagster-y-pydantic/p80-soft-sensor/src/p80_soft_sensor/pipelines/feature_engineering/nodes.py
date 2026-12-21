"""Nodos de ingeniería de variables: Bloques de operación, etiqueta y tabla diaria."""

import pandas as pd

from p80_soft_sensor import soft_sensor
from p80_soft_sensor.contracts import FeatureParams, LabelParams


def build_blocks(grinding_hourly_valid: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Promedia las variables horarias en bloques de operación."""
    feature_params = FeatureParams.model_validate(params)
    features = soft_sensor.hourly_features(
        grinding_hourly_valid,
        feature_params.running_min_tph,
    )
    return soft_sensor.block_means(
        features,
        feature_params.block_h,
        feature_params.min_running_h,
    )


def build_labels(p80_lab_valid: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Limpia la etiqueta diaria con las reglas del proceso."""
    label_params = LabelParams.model_validate(params)
    return soft_sensor.clean_labels(
        p80_lab_valid,
        list(label_params.valid_range_um),
        label_params.artefact_days,
        label_params.artefact_min_um,
    )


def build_training_table(
    grinding_blocks: pd.DataFrame,
    p80_labels: pd.DataFrame,
    params: dict,
) -> pd.DataFrame:
    """Une las variables medias de cada día de producción con su P80 válido."""
    feature_params = FeatureParams.model_validate(params)
    return soft_sensor.training_table(
        grinding_blocks,
        p80_labels,
        feature_params.day_end_h,
        feature_params.min_blocks,
    )

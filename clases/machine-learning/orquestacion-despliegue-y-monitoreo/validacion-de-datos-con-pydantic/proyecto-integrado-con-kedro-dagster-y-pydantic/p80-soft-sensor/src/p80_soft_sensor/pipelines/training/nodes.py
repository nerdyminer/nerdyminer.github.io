"""Nodos de entrenamiento: Ajuste, evaluación y ficha del modelo."""

import logging
from datetime import UTC, datetime

import pandas as pd
from sklearn.pipeline import Pipeline

from p80_soft_sensor import soft_sensor
from p80_soft_sensor.contracts import ModelCard, TrainingParams

logger = logging.getLogger(__name__)


def fit_p80_model(training_days: pd.DataFrame, params: dict) -> Pipeline:
    """Ajusta la red elástica con los días anteriores al inicio del periodo de prueba."""
    training_params = TrainingParams.model_validate(params)
    train = training_days[training_days.index < pd.Timestamp(training_params.test_start)]
    return soft_sensor.fit_model(
        train,
        training_params.features,
        training_params.cv_splits,
        training_params.l1_ratio,
    )


def evaluate_model(
    p80_model: Pipeline,
    training_days: pd.DataFrame,
    params: dict,
) -> pd.DataFrame:
    """Compara la estimación del periodo de prueba con la persistencia del ensayo."""
    training_params = TrainingParams.model_validate(params)
    features = list(p80_model.feature_names_in_)
    return (
        training_days[["p80_um"]]
        .assign(
            p80_hat_um=p80_model.predict(training_days[features]),
            persistence_um=training_days["p80_um"].shift(1),
        )
        .loc[lambda df: df.index >= pd.Timestamp(training_params.test_start)]
    )


def write_model_card(
    p80_model: Pipeline,
    model_evaluation: pd.DataFrame,
    training_days: pd.DataFrame,
    params: dict,
) -> dict:
    """Construye la ficha del modelo y la valida antes de guardarla."""
    training_params = TrainingParams.model_validate(params)
    train_index = training_days.index[
        training_days.index < pd.Timestamp(training_params.test_start)
    ]
    regressor = p80_model[-1]
    features = list(p80_model.feature_names_in_)

    card = ModelCard(
        model_type="ElasticNetCV",
        trained_at=datetime.now(UTC).replace(microsecond=0),
        train_start=train_index.min().date(),
        train_end=train_index.max().date(),
        test_start=training_params.test_start,
        train_days=len(train_index),
        test_days=len(model_evaluation),
        features=features,
        alpha=regressor.alpha_,
        l1_ratio=regressor.l1_ratio_,
        coefficients=dict(zip(features, regressor.coef_.round(3).tolist(), strict=True)),
        rmse_model_um=round(
            soft_sensor.rmse(model_evaluation["p80_um"] - model_evaluation["p80_hat_um"]),
            2,
        ),
        rmse_persistence_um=round(
            soft_sensor.rmse(
                model_evaluation["p80_um"] - model_evaluation["persistence_um"]
            ),
            2,
        ),
    )
    logger.info(
        "Ficha del modelo: RMSE %.2f µm frente a %.2f µm de la persistencia.",
        card.rmse_model_um,
        card.rmse_persistence_um,
    )
    return card.model_dump(mode="json")

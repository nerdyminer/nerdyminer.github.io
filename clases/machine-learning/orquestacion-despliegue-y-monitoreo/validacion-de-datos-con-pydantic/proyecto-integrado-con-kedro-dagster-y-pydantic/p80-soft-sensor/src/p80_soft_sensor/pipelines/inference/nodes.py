"""Nodo de inferencia: Estima el P80 por bloque y valida cada estimación antes de entregarla."""

import logging

import pandas as pd
from pydantic import TypeAdapter
from sklearn.pipeline import Pipeline

from p80_soft_sensor.contracts import P80Estimate

logger = logging.getLogger(__name__)

# Adaptador que valida una lista completa de estimaciones de una sola vez.
ESTIMATES_ADAPTER = TypeAdapter(list[P80Estimate])


def estimate_p80(p80_model: Pipeline, grinding_blocks: pd.DataFrame) -> pd.DataFrame:
    """Estima el P80 en cada bloque con todas las variables del modelo disponibles."""
    features = list(p80_model.feature_names_in_)
    complete = grinding_blocks[features].dropna()
    estimates = pd.DataFrame(
        {
            "block_end": complete.index,
            "p80_hat_um": p80_model.predict(complete),
        }
    )

    # Si una sola estimación sale del rango físico, la validación falla y el nodo se detiene:
    # Ninguna estimación de esta corrida llega a quien la consume.
    ESTIMATES_ADAPTER.validate_python(estimates.to_dict(orient="records"))
    logger.info(
        "Estimaciones: %d bloques de %d, entre %.1f y %.1f µm.",
        len(estimates),
        len(grinding_blocks),
        estimates["p80_hat_um"].min(),
        estimates["p80_hat_um"].max(),
    )
    return estimates.set_index("block_end")

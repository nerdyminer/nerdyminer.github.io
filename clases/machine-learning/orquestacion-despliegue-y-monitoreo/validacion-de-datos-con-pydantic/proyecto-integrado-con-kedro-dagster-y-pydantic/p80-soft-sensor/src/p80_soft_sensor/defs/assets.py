"""
Assets del ciclo de vida del sensor virtual de P80.

Cada asset representa el resultado de una etapa y se materializa ejecutando el pipeline de
Kedro correspondiente. Los datos quedan donde los deja el catálogo de Kedro: Dagster no los
guarda ni los mueve, sólo registra metadatos que resumen cada materialización.
"""

import dagster as dg

from p80_soft_sensor.defs.resources import KedroProjectResource


class TrainingConfig(dg.Config):
    """Variables del modelo para una corrida. Si es None, se usan las de los parámetros."""

    features: list[str] | None = None


@dg.asset(group_name="validation", kinds={"kedro", "pydantic"})
def validated_inputs(kedro: KedroProjectResource) -> dg.MaterializeResult:
    """Lecturas del historizador y ensayos del laboratorio que cumplen sus contratos."""
    kedro.run("data_validation")
    rejections = kedro.load("validation_rejections")
    counts = rejections["source"].value_counts()
    return dg.MaterializeResult(
        metadata={
            "hourly_rejected": int(counts.get("historizador", 0)),
            "lab_rejected": int(counts.get("laboratorio", 0)),
        }
    )


@dg.asset(group_name="features", kinds={"kedro"}, deps=[validated_inputs])
def model_features(kedro: KedroProjectResource) -> dg.MaterializeResult:
    """Variables por bloque de operación, etiqueta diaria y tabla de entrenamiento."""
    kedro.run("feature_engineering")
    training_days = kedro.load("training_days")
    return dg.MaterializeResult(
        metadata={
            "training_days": len(training_days),
            "first_day": str(training_days.index.min().date()),
            "last_day": str(training_days.index.max().date()),
        }
    )


@dg.asset(group_name="modeling", kinds={"kedro", "sklearn"}, deps=[model_features])
def p80_model(config: TrainingConfig, kedro: KedroProjectResource) -> dg.MaterializeResult:
    """Red elástica ajustada, evaluada y descrita en su ficha."""
    runtime_params = None
    if config.features is not None:
        runtime_params = {"training": {"features": config.features}}
    kedro.run("training", runtime_params=runtime_params)

    card = kedro.load("model_card")
    return dg.MaterializeResult(
        metadata={
            "features": len(card["features"]),
            "rmse_model_um": card["rmse_model_um"],
            "rmse_persistence_um": card["rmse_persistence_um"],
            "skill_vs_persistence": card["skill_vs_persistence"],
        }
    )


@dg.asset(group_name="modeling", kinds={"kedro", "pydantic"}, deps=[p80_model])
def p80_estimates(kedro: KedroProjectResource) -> dg.MaterializeResult:
    """Estimación del P80 en cada bloque de operación, validada contra su contrato."""
    kedro.run("inference")
    estimates = kedro.load("p80_estimates")
    return dg.MaterializeResult(
        metadata={
            "blocks": len(estimates),
            "p80_min_um": round(float(estimates["p80_hat_um"].min()), 1),
            "p80_max_um": round(float(estimates["p80_hat_um"].max()), 1),
        }
    )

"""Chequeos de calidad del ciclo de vida del sensor virtual de P80."""

import dagster as dg

from p80_soft_sensor.defs.assets import p80_model, validated_inputs
from p80_soft_sensor.defs.resources import KedroProjectResource

# Fracción máxima de horas del historizador que puede rechazar el contrato.
MAX_HOURLY_REJECTION = 0.05

# Archivos del laboratorio cuyo rechazo ya se revisó con el laboratorio. Un rechazo nuevo
# hace fallar el chequeo hasta que alguien lo revise y lo agregue a esta lista.
REVIEWED_LAB_FILES = {"2018-02-12.csv"}


@dg.asset_check(asset=validated_inputs)
def hourly_rejection_rate(kedro: KedroProjectResource) -> dg.AssetCheckResult:
    """Avisa si el contrato rechaza más del 5% de las horas del historizador."""
    rejections = kedro.load("validation_rejections")
    hourly_rejected = rejections[rejections["source"].eq("historizador")]
    hourly_valid = kedro.load("grinding_hourly_valid")
    rate = len(hourly_rejected) / (len(hourly_rejected) + len(hourly_valid))
    return dg.AssetCheckResult(
        passed=rate <= MAX_HOURLY_REJECTION,
        severity=dg.AssetCheckSeverity.WARN,
        metadata={
            "rejection_rate": round(rate, 4),
            "top_error": hourly_rejected["error_type"].mode().iat[0],
        },
    )


@dg.asset_check(asset=validated_inputs)
def new_lab_rejections(kedro: KedroProjectResource) -> dg.AssetCheckResult:
    """Avisa si el laboratorio entregó archivos rechazados que nadie ha revisado."""
    rejections = kedro.load("validation_rejections")
    lab_files = set(rejections.loc[rejections["source"].eq("laboratorio"), "record"])
    new_files = sorted(lab_files - REVIEWED_LAB_FILES)
    return dg.AssetCheckResult(
        passed=not new_files,
        severity=dg.AssetCheckSeverity.WARN,
        metadata={"new_files": ", ".join(new_files) or "ninguno"},
    )


@dg.asset_check(asset=p80_model, blocking=True)
def beats_persistence(kedro: KedroProjectResource) -> dg.AssetCheckResult:
    """El modelo debe equivocarse menos que repetir el ensayo del día anterior."""
    card = kedro.load("model_card")
    return dg.AssetCheckResult(
        passed=card["rmse_model_um"] < card["rmse_persistence_um"],
        severity=dg.AssetCheckSeverity.ERROR,
        metadata={
            "rmse_model_um": card["rmse_model_um"],
            "rmse_persistence_um": card["rmse_persistence_um"],
        },
    )

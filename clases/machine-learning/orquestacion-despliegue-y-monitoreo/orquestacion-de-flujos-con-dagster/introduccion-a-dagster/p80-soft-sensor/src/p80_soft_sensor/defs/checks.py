"""Chequeos de calidad sobre los assets del sensor virtual de P80."""

import dagster as dg
import pandas as pd

from p80_soft_sensor import soft_sensor

# Umbrales de los chequeos.
MAX_DISCARDED_SHARE = 0.10
MIN_BLOCK_COVERAGE = 0.80


@dg.asset_check(asset="raw_p80_lab", blocking=True)
def one_sample_per_day(raw_p80_lab: pd.DataFrame) -> dg.AssetCheckResult:
    """El laboratorio debe reportar a lo más un ensayo por día de producción."""
    days = raw_p80_lab["sample_time"].dt.normalize()
    duplicated = int(days.duplicated().sum())
    return dg.AssetCheckResult(
        passed=duplicated == 0,
        metadata={"duplicated_days": duplicated},
    )


@dg.asset_check(asset="p80_labels")
def discarded_labels_share(p80_labels: pd.DataFrame) -> dg.AssetCheckResult:
    """Avisa si se descarta más del 10% de los ensayos de laboratorio."""
    share = float(p80_labels["status"].ne("válido").mean())
    return dg.AssetCheckResult(
        passed=share <= MAX_DISCARDED_SHARE,
        severity=dg.AssetCheckSeverity.WARN,
        metadata={"discarded_share": round(share, 3)},
    )


@dg.asset_check(asset="grinding_blocks")
def block_coverage(grinding_blocks: pd.DataFrame) -> dg.AssetCheckResult:
    """Avisa si menos del 80% de los bloques posibles tiene el molino en operación."""
    span_h = (grinding_blocks.index.max() - grinding_blocks.index.min()) / pd.Timedelta(
        hours=2
    )
    coverage = len(grinding_blocks) / (span_h + 1)
    return dg.AssetCheckResult(
        passed=coverage >= MIN_BLOCK_COVERAGE,
        severity=dg.AssetCheckSeverity.WARN,
        metadata={"coverage": round(coverage, 3)},
    )


@dg.asset_check(asset="model_evaluation")
def beats_persistence(model_evaluation: pd.DataFrame) -> dg.AssetCheckResult:
    """El sensor debe superar a repetir el ensayo del día anterior en el periodo de prueba."""
    rmse_model = soft_sensor.rmse(
        model_evaluation["p80_um"] - model_evaluation["p80_hat_um"]
    )
    rmse_persistence = soft_sensor.rmse(
        model_evaluation["p80_um"] - model_evaluation["persistence_um"]
    )
    return dg.AssetCheckResult(
        passed=rmse_model < rmse_persistence,
        metadata={
            "rmse_model_um": round(rmse_model, 2),
            "rmse_persistence_um": round(rmse_persistence, 2),
            "skill": round(1 - rmse_model / rmse_persistence, 3),
        },
    )

"""Assets de procesamiento: Bloques de operación y etiqueta diaria."""

import dagster as dg
import pandas as pd

from p80_soft_sensor import soft_sensor
from p80_soft_sensor.defs.partitions import plant_days


class ProcessingConfig(dg.Config):
    """Parámetros del cálculo de variables por bloque."""

    running_min_tph: float = 400.0
    block_h: int = 2
    min_running_h: int = 2


class LabelConfig(dg.Config):
    """Parámetros de la limpieza de la etiqueta diaria."""

    valid_range_um: list[float] = [100.0, 550.0]
    artefact_days: list[int] = [11, 16]
    artefact_min_um: float = 340.0


@dg.asset(
    group_name="processing",
    kinds={"pandas"},
    partitions_def=plant_days,
    backfill_policy=dg.BackfillPolicy.single_run(),
)
def grinding_blocks(
    context: dg.AssetExecutionContext,
    config: ProcessingConfig,
    grinding_hourly: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame]:
    """Variables del modelo promediadas en bloques de 2 h con el molino en operación."""
    # Calculamos los bloques de cada día por separado: Así, el bloque que termina a la
    # medianoche queda en el día de sus dos horas de operación.
    values = {}
    for key_i, hourly_i in grinding_hourly.items():
        features_i = soft_sensor.hourly_features(hourly_i, config.running_min_tph)
        values[key_i] = soft_sensor.block_means(
            features_i,
            config.block_h,
            config.min_running_h,
        )

    # Avisamos de los días sin ningún bloque con el molino en operación: No son un error,
    # pero quien opere el proyecto debe saber que esos días no tendrán estimación.
    empty_days = [key_i for key_i, blocks_i in values.items() if blocks_i.empty]
    for key_i in empty_days:
        context.log.warning(
            f"El día {key_i} no tiene bloques con el molino en operación."
        )

    # Registramos cuántos bloques posibles sobrevivieron al filtro de operación.
    blocks = sum(len(blocks_i) for blocks_i in values.values())
    possible = len(values) * 24 // config.block_h
    context.add_output_metadata(
        {
            "blocks": blocks,
            "coverage": round(blocks / possible, 3),
        }
    )
    return values


@dg.asset(
    group_name="processing",
    kinds={"pandas"},
    automation_condition=dg.AutomationCondition.eager(),
)
def p80_labels(
    context: dg.AssetExecutionContext,
    config: LabelConfig,
    p80_lab_assays: pd.DataFrame,
) -> pd.DataFrame:
    """Etiqueta diaria de P80, con el motivo de descarte de cada ensayo no válido."""
    labels = soft_sensor.clean_labels(
        p80_lab_assays,
        config.valid_range_um,
        config.artefact_days,
        config.artefact_min_um,
    )

    # Registramos el conteo de ensayos por estado.
    counts = labels["status"].value_counts()
    context.add_output_metadata(
        {status_i: int(n_i) for status_i, n_i in counts.items()}
    )
    return labels

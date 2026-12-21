"""Assets de modelamiento: Tabla de entrenamiento, modelo, evaluación y estimaciones."""

import dagster as dg
import pandas as pd

from p80_soft_sensor import soft_sensor
from p80_soft_sensor.defs.partitions import plant_days

# Reentrenamos el modelo los lunes a las 06:00, hora de la planta.
WEEKLY_RETRAIN = dg.AutomationCondition.on_cron(
    "0 6 * * 1",
    cron_timezone="America/Santiago",
)


class ModelConfig(dg.Config):
    """Parámetros del ajuste y de la evaluación del modelo."""

    test_start: str = "2018-04-01"
    day_end_h: int = 19
    min_blocks: int = 6
    cv_splits: int = 5
    l1_ratio: list[float] = [0.1, 0.5, 0.9, 1.0]


@dg.asset(
    group_name="modeling",
    kinds={"pandas"},
    automation_condition=WEEKLY_RETRAIN,
)
def training_days(
    config: ModelConfig,
    grinding_blocks: dict[str, pd.DataFrame],
    p80_labels: pd.DataFrame,
) -> pd.DataFrame:
    """Tabla diaria que une las variables medias de cada día con su P80 válido."""
    # Reunimos los bloques de todas las particiones disponibles.
    blocks = pd.concat(grinding_blocks.values()).sort_index()
    return soft_sensor.training_table(
        blocks,
        p80_labels,
        config.day_end_h,
        config.min_blocks,
    )


@dg.asset(
    group_name="modeling",
    kinds={"sklearn"},
    automation_condition=WEEKLY_RETRAIN,
)
def p80_model(
    context: dg.AssetExecutionContext,
    config: ModelConfig,
    training_days: pd.DataFrame,
):
    """Red elástica ajustada con los días anteriores al inicio del periodo de prueba."""
    train = training_days[training_days.index < config.test_start]
    model = soft_sensor.fit_model(train, config.cv_splits, config.l1_ratio)

    # Registramos el tamaño del entrenamiento y los coeficientes estandarizados.
    coefficients = dict(zip(soft_sensor.FEATURES, model[-1].coef_.round(2)))
    context.add_output_metadata(
        {
            "train_days": len(train),
            "coefficients": dg.MetadataValue.json(
                {name_i: float(value_i) for name_i, value_i in coefficients.items()}
            ),
        }
    )
    return model


@dg.asset(
    group_name="modeling",
    kinds={"pandas"},
    automation_condition=dg.AutomationCondition.eager(),
)
def model_evaluation(
    context: dg.AssetExecutionContext,
    config: ModelConfig,
    p80_model,
    training_days: pd.DataFrame,
) -> pd.DataFrame:
    """Estimación diaria del periodo de prueba, comparada con la persistencia del ensayo."""
    # Estimamos todos los días y comparamos con el ensayo del día anterior.
    evaluation = (
        training_days[["p80_um"]]
        .assign(
            p80_hat_um=p80_model.predict(training_days[soft_sensor.FEATURES]),
            persistence_um=training_days["p80_um"].shift(1),
        )
        .loc[lambda df: df.index >= config.test_start]
    )

    # Registramos el error de ambos métodos en el periodo de prueba.
    context.add_output_metadata(
        {
            "test_days": len(evaluation),
            "rmse_model_um": round(
                soft_sensor.rmse(evaluation["p80_um"] - evaluation["p80_hat_um"]),
                2,
            ),
            "rmse_persistence_um": round(
                soft_sensor.rmse(evaluation["p80_um"] - evaluation["persistence_um"]),
                2,
            ),
        }
    )
    return evaluation


@dg.asset(
    group_name="modeling",
    kinds={"pandas"},
    partitions_def=plant_days,
    backfill_policy=dg.BackfillPolicy.single_run(),
    automation_condition=dg.AutomationCondition.eager(),
)
def p80_estimates_2h(
    p80_model,
    grinding_blocks: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame]:
    """Estimación del P80 en cada bloque de 2 h con el molino en operación."""
    # Guardamos la media de entrenamiento de cada variable, que el escalador ya conoce.
    train_means = pd.Series(p80_model[0].mean_, index=soft_sensor.FEATURES)

    values = {}
    for key_i, blocks_i in grinding_blocks.items():
        # Completamos los NaN de cada bloque con la mediana de su variable en el día y, si
        # la variable no tiene datos en todo el día, con su media de entrenamiento.
        features_i = blocks_i[soft_sensor.FEATURES]
        features_i = features_i.fillna(features_i.median()).fillna(train_means)
        values[key_i] = pd.DataFrame(
            {"p80_hat_um": p80_model.predict(features_i) if len(features_i) else []},
            index=blocks_i.index,
        )
    return values

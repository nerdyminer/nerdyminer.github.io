"""Assets del sensor virtual de P80: Desde las fuentes de planta hasta la estimación cada 2 h."""

import dagster as dg
import pandas as pd

from p80_soft_sensor import soft_sensor
from p80_soft_sensor.defs.resources import PlantDataResource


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


class ModelConfig(dg.Config):
    """Parámetros del ajuste y de la evaluación del modelo."""

    test_start: str = "2018-04-01"
    day_end_h: int = 19
    min_blocks: int = 6
    cv_splits: int = 5
    l1_ratio: list[float] = [0.1, 0.5, 0.9, 1.0]


@dg.asset(group_name="ingestion", kinds={"pandas", "csv"})
def raw_grinding_hourly(plant_data: PlantDataResource) -> pd.DataFrame:
    """Señales horarias del circuito de molienda, tal como llegan del historizador."""
    return plant_data.read_hourly()


@dg.asset(group_name="ingestion", kinds={"pandas", "csv"})
def raw_p80_lab(plant_data: PlantDataResource) -> pd.DataFrame:
    """Ensayos diarios de P80 de la alimentación a flotación, tal como llegan del laboratorio."""
    return plant_data.read_lab()


@dg.asset(group_name="processing", kinds={"pandas"})
def grinding_blocks(
    context: dg.AssetExecutionContext,
    config: ProcessingConfig,
    raw_grinding_hourly: pd.DataFrame,
) -> pd.DataFrame:
    """Variables del modelo promediadas en bloques de 2 h con el molino en operación."""
    # Calculamos las variables horarias y las promediamos por bloque.
    features = soft_sensor.hourly_features(raw_grinding_hourly, config.running_min_tph)
    blocks = soft_sensor.block_means(features, config.block_h, config.min_running_h)

    # Registramos cuántos bloques posibles sobrevivieron al filtro de operación.
    possible = len(raw_grinding_hourly) // config.block_h
    context.add_output_metadata(
        {
            "blocks": len(blocks),
            "coverage": round(len(blocks) / possible, 3),
        }
    )
    return blocks


@dg.asset(group_name="processing", kinds={"pandas"})
def p80_labels(
    context: dg.AssetExecutionContext,
    config: LabelConfig,
    raw_p80_lab: pd.DataFrame,
) -> pd.DataFrame:
    """Etiqueta diaria de P80, con el motivo de descarte de cada ensayo no válido."""
    labels = soft_sensor.clean_labels(
        raw_p80_lab,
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


@dg.asset(group_name="modeling", kinds={"pandas"})
def training_days(
    config: ModelConfig,
    grinding_blocks: pd.DataFrame,
    p80_labels: pd.DataFrame,
) -> pd.DataFrame:
    """Tabla diaria que une las variables medias de cada día con su P80 válido."""
    return soft_sensor.training_table(
        grinding_blocks,
        p80_labels,
        config.day_end_h,
        config.min_blocks,
    )


@dg.asset(group_name="modeling", kinds={"sklearn"})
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


@dg.asset(group_name="modeling", kinds={"pandas"})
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


@dg.asset(group_name="modeling", kinds={"pandas"})
def p80_estimates_2h(p80_model, grinding_blocks: pd.DataFrame) -> pd.DataFrame:
    """Estimación del P80 en cada bloque de 2 h con el molino en operación."""
    # Completamos los NaN de cada bloque con la mediana de su variable.
    features = grinding_blocks[soft_sensor.FEATURES]
    features = features.fillna(features.median())
    return pd.DataFrame(
        {"p80_hat_um": p80_model.predict(features)},
        index=grinding_blocks.index,
    )

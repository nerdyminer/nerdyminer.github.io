"""Lógica del sensor virtual de P80, independiente de Kedro y de Dagster.

El P80 de la alimentación a flotación se mide con un ensayo manual de laboratorio, una vez por
día de producción. Este módulo reúne las funciones que transforman las señales horarias de
molienda en variables por bloques de dos horas, limpian la etiqueta diaria y ajustan un
modelo lineal que estima el P80 en cada bloque.

Como el modelo es lineal en sus variables, la media de sus estimaciones sobre los bloques
de un día coincide con la estimación sobre las variables medias de ese día. Por eso lo
ajustamos con los promedios diarios (la granularidad de la etiqueta) y lo aplicamos a cada bloque.

El módulo registra sus decisiones con el logger estándar `p80_soft_sensor`, sin depender de
Kedro ni de Dagster. Quien lo use decide dónde terminan esos mensajes.
"""

import logging
from typing import get_args

import numpy as np
import pandas as pd
from sklearn.linear_model import ElasticNetCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from p80_soft_sensor.contracts import FeatureName

# Logger del módulo. Dagster lo captura si figura en `python_logs` de `dagster.yaml`.
logger = logging.getLogger("p80_soft_sensor")

# Variables disponibles, en el orden en que las declara el contrato `FeatureName`.
FEATURES = list(get_args(FeatureName))


def hourly_features(hourly: pd.DataFrame, running_min_tph: float) -> pd.DataFrame:
    """
    Calcula las variables horarias del modelo a partir de las señales de molienda.

    Parámetros:
        hourly: Señales horarias, indexadas por la marca de tiempo del inicio de cada hora.
        running_min_tph: Alimentación mínima, en t/h, para considerar que el molino SAG opera.

    Retorna:
        Una tabla con las variables de `FEATURES` y la columna Booleana `running`. Las
        horas con el molino detenido quedan con `NaN` en todas las variables.
    """
    # Identificamos las horas de operación normal.
    running = hourly["feed_tph"].ge(running_min_tph)
    feed_tph = hourly["feed_tph"].where(running)

    # Normalizamos potencias, pebbles y agua por la alimentación.
    features = pd.DataFrame(
        {
            "feed_tph": feed_tph,
            "sag_kwh_t": hourly["sag_power_kw"] / feed_tph,
            "ball_mill_kwh_t": hourly["ball_mill_power_kw"] / feed_tph,
            "sag_solids_pct": hourly["sag_solids_pct"].where(
                hourly["sag_solids_pct"].between(50, 90)
            ),
            "cyclone_pressure_bar": hourly["cyclone_pressure_bar"],
            "pebbles_ratio": hourly["pebbles_tph"].clip(lower=0) / feed_tph,
            "water_m3_t": hourly["sag_water_m3h"].clip(lower=0) / feed_tph,
            "ore_bwi_kwh_t": hourly["ore_bwi_kwh_t"].where(
                hourly["ore_bwi_kwh_t"].between(5, 25)
            ),
            "ore_axb": hourly["ore_axb"],
        },
        index=hourly.index,
    )
    return features.where(running, axis=0).assign(running=running)


def block_means(
    features: pd.DataFrame, block_h: int, min_running_h: int
) -> pd.DataFrame:
    """
    Promedia las variables horarias en bloques de `block_h` horas.

    Parámetros:
        features: Salida de `hourly_features()`.
        block_h: Duración de cada bloque, en horas.
        min_running_h: Horas de operación mínimas para conservar un bloque.

    Retorna:
        Una tabla indexada por el término de cada bloque (`block_end`). La hora que comienza a
        las 06:00, por ejemplo, pertenece al bloque que termina a las 08:00.
    """
    # Asignamos cada hora al término de su bloque.
    block_end = (features.index + pd.Timedelta(hours=1)).ceil(f"{block_h}h")

    # Promediamos y contamos las horas de operación de cada bloque.
    means = features[FEATURES].groupby(block_end).mean()
    running_h = features["running"].groupby(block_end).sum()

    # Conservamos sólo los bloques con suficiente operación.
    blocks = means[running_h.reindex(means.index).ge(min_running_h)]
    blocks.index.name = "block_end"
    return blocks


def production_day(block_end: pd.DatetimeIndex, day_end_h: int) -> pd.DatetimeIndex:
    """
    Retorna el día de producción al que pertenece cada bloque.

    El día de producción D va desde las `day_end_h` horas de D-1 hasta las `day_end_h` horas de
    D. Un bloque pertenece al día en que termina.
    """
    return (block_end - pd.Timedelta(hours=day_end_h)).ceil("D")


def clean_labels(
    lab: pd.DataFrame,
    valid_range_um: list[float],
    artefact_days: list[int],
    artefact_min_um: float,
) -> pd.DataFrame:
    """
    Limpia la etiqueta diaria de P80 y marca los valores descartados.

    Parámetros:
        lab: Ensayos de laboratorio, con las columnas `sample_time` y `p80_um`.
        valid_range_um: Rango físicamente plausible del P80, en micrones.
        artefact_days: Días del mes en que se repite un valor anómalo del ensayo.
        artefact_min_um: P80 mínimo, en micrones, de ese valor anómalo.

    Retorna:
        Una tabla indexada por día de producción, con el P80, una columna `status` que indica
        si el ensayo es válido y, si no lo es, por qué se descartó.
    """
    # Indexamos cada ensayo por su día de producción.
    labels = lab.assign(day=lab["sample_time"].dt.normalize()).set_index("day")

    # Clasificamos cada ensayo.
    low, high = valid_range_um
    out_of_range = ~labels["p80_um"].between(low, high)
    artefact = labels.index.day.isin(artefact_days) & labels["p80_um"].ge(
        artefact_min_um
    )
    status = np.select(
        [out_of_range, artefact],
        ["fuera de rango", "artefacto recurrente"],
        default="válido",
    )

    # Registramos cuántos ensayos se descartan y por qué.
    logger.info(
        "Ensayos descartados: %d fuera de rango y %d artefactos recurrentes, de %d.",
        int((status == "fuera de rango").sum()),
        int((status == "artefacto recurrente").sum()),
        len(status),
    )
    return labels[["p80_um"]].assign(status=status)


def training_table(
    blocks: pd.DataFrame,
    labels: pd.DataFrame,
    day_end_h: int,
    min_blocks: int,
) -> pd.DataFrame:
    """
    Construye la tabla de entrenamiento a la granularidad diaria de la etiqueta.

    Parámetros:
        blocks: Variables por bloque, salida de `block_means()`.
        labels: Etiquetas limpias, salida de `clean_labels()`.
        day_end_h: Hora de término del día de producción.
        min_blocks: Bloques válidos mínimos para que un día entre a la tabla.

    Retorna:
        Una fila por día con las variables medias, el número de bloques y el P80.
    """
    # Promediamos los bloques de cada día de producción.
    day = production_day(blocks.index, day_end_h)
    daily = blocks.groupby(day).mean().assign(n_blocks=blocks.groupby(day).size())
    daily.index.name = "day"

    # Unimos la etiqueta válida y descartamos los días incompletos.
    valid = labels.loc[labels["status"].eq("válido"), "p80_um"]
    return (
        daily.join(valid, how="inner")
        .query("n_blocks >= @min_blocks")
        .dropna(subset=FEATURES)
    )


def fit_model(
    table: pd.DataFrame,
    features: list[str],
    cv_splits: int,
    l1_ratio: list[float],
) -> Pipeline:
    """
    Ajusta una red elástica estandarizada sobre la tabla diaria de entrenamiento.

    La regularización se elige por validación cruzada respetando el orden temporal de los días.
    El modelo recuerda los nombres de sus variables en `feature_names_in_`.
    """
    model = make_pipeline(
        StandardScaler(),
        ElasticNetCV(
            l1_ratio=l1_ratio,
            cv=TimeSeriesSplit(n_splits=cv_splits),
            max_iter=50_000,
            random_state=42,
        ),
    )
    model.fit(table[features], table["p80_um"])

    # Registramos la regularización que eligió la validación cruzada.
    regressor = model[-1]
    logger.info(
        "Red elástica ajustada con %d días y %d variables: alpha = %.4f, l1_ratio = %.2f.",
        len(table),
        len(features),
        regressor.alpha_,
        regressor.l1_ratio_,
    )
    return model


def rmse(error: pd.Series) -> float:
    """Raíz del error cuadrático medio de una serie de errores, ignorando los `NaN`."""
    return float(np.sqrt(np.mean(error.dropna() ** 2)))

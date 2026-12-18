"""Nodos del pipeline de inferencia: Aplicar el modelo entrenado a pilares nuevos."""

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def parse_new_pillars(new_pillars, id_column: str) -> pd.DataFrame:
    """Convierte los pilares nuevos en una tabla y valida sus identificadores.

    A diferencia de `prepare_pillars()`, esta función no descarta las columnas
    constantes: Con pocos pilares nuevos, una columna puede tomar un solo valor por
    azar, y descartarla dejaría al modelo sin una de sus características.

    Parámetros:
        new_pillars: Pilares que se desea evaluar, con las mismas columnas de la base
            geotécnica. Puede ser una tabla de Pandas o una lista de diccionarios,
            como la que llega en una solicitud HTTP.
        id_column: Nombre de la columna que identifica a cada pilar.

    Retorna:
        Tabla con el identificador renombrado a `pillar_id`.
    """
    pillars = pd.DataFrame(new_pillars)

    # Verificamos que cada pilar tenga un identificador único.
    if id_column not in pillars:
        raise ValueError(f"A los pilares nuevos les falta la columna {id_column}.")
    if pillars[id_column].duplicated().any():
        raise ValueError(f"La columna {id_column} contiene identificadores repetidos.")

    logger.info("Recibidos %d pilares nuevos", len(pillars))
    return pillars.rename(columns={id_column: "pillar_id"})


def score_pillars(
    pillars,
    classifier,
    features: list[str],
    location_columns: list[str],
    priority_threshold: float,
) -> pd.DataFrame:
    """Estima la probabilidad de daño de pilares nuevos y les asigna una prioridad.

    Parámetros:
        pillars: Pilares nuevos con sus características derivadas.
        classifier: Clasificador entrenado por el pipeline de ciencia de datos.
        features: Características que usa el clasificador, en el orden del entrenamiento.
        location_columns: Columnas de ubicación que se conservan en la salida.
        priority_threshold: Probabilidad desde la cual un pilar se marca como prioritario.

    Retorna:
        Tabla con el identificador, la ubicación, la probabilidad y la prioridad,
        ordenada de mayor a menor probabilidad.
    """
    pillars = pd.DataFrame(pillars)

    # Verificamos que lleguen todas las columnas que necesita el modelo.
    missing = [column_i for column_i in features if column_i not in pillars]
    if missing:
        raise ValueError(f"A los pilares nuevos les faltan las columnas {missing}.")

    return (
        pillars[["pillar_id", *location_columns]]
        .assign(
            collapse_proba=classifier.predict_proba(pillars[features])[:, 1],
            priority=lambda df: (
                df["collapse_proba"]
                .ge(priority_threshold)
                .map({True: "high", False: "normal"})
            ),
        )
        .sort_values("collapse_proba", ascending=False)
        .reset_index(drop=True)
    )

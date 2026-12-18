"""Nodos del pipeline de procesamiento de datos.

Cada función recibe objetos de Python y retorna objetos de Python: No sabe de dónde
vienen los datos ni dónde se guardarán. Esa responsabilidad es del catálogo.
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def prepare_pillars(pillars_raw: pd.DataFrame, id_column: str) -> pd.DataFrame:
    """Valida y ordena la tabla cruda de pilares.

    Parámetros:
        pillars_raw: Tabla cruda, tal como llega desde el archivo CSV.
        id_column: Nombre de la columna que identifica a cada pilar.

    Retorna:
        Tabla con el identificador renombrado a `pillar_id`, sin columnas constantes.
    """
    # Verificamos que cada pilar aparezca una sola vez.
    if pillars_raw[id_column].duplicated().any():
        raise ValueError(f"La columna {id_column} contiene identificadores repetidos.")

    # Detectamos las columnas que toman un único valor: No aportan información.
    constant_columns = [
        column_i for column_i in pillars_raw.columns if pillars_raw[column_i].nunique() == 1
    ]
    logger.info("Columnas constantes descartadas: %s", constant_columns)

    return (
        pillars_raw
        .rename(columns={id_column: "pillar_id"})
        .drop(columns=constant_columns)
        .sort_values("pillar_id")
        .reset_index(drop=True)
    )


def create_features(pillars_primary: pd.DataFrame) -> pd.DataFrame:
    """Agrega las características derivadas que usará el modelo.

    Parámetros:
        pillars_primary: Tabla validada de pilares.

    Retorna:
        Tabla de entrada del modelo, con la norma de las deformaciones de corte y el
        factor de amplificación del esfuerzo vertical.
    """
    # Resumimos las tres deformaciones de corte en una sola magnitud.
    shear_columns = ["xy_shear_strain", "xz_shear_strain", "yz_shear_strain"]

    return (
        pillars_primary
        .assign(
            shear_strain_norm=lambda df: np.sqrt((df[shear_columns] ** 2).sum(axis=1)),
            stress_amplification=lambda df: (
                df["z_axis_tz_stress"] / df["z_axis_pm_stress"]
            ),
        )
        .drop(columns=shear_columns)
    )

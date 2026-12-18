"""Nodos del pipeline de reporte."""

import pandas as pd


def compare_models(
    logistic_metrics: pd.DataFrame,
    random_forest_metrics: pd.DataFrame,
    ranking_metric: str,
) -> pd.DataFrame:
    """Reúne las métricas de ambos modelos en una sola tabla ordenada.

    Parámetros:
        logistic_metrics: Métricas de la regresión logística.
        random_forest_metrics: Métricas del bosque aleatorio.
        ranking_metric: Métrica con la que se ordenan los modelos.

    Retorna:
        Tabla con una fila por modelo y una columna por métrica.
    """
    return (
        pd.concat(
            {
                "logistic": logistic_metrics.set_index("metric")["value"],
                "random_forest": random_forest_metrics.set_index("metric")["value"],
            },
            axis=1,
        )
        .T
        .rename_axis("model")
        .sort_values(ranking_metric, ascending=False)
        .reset_index()
    )

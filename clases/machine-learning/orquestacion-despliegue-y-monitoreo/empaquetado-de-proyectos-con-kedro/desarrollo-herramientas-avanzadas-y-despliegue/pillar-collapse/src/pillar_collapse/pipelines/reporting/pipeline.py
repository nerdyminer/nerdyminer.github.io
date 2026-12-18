"""Pipeline de reporte."""

import warnings

from kedro.pipeline import Node, Pipeline

from .nodes import compare_models


def create_pipeline(**kwargs) -> Pipeline:
    # Kedro advierte cuando un nodo usa nombres con punto, porque el punto está
    # reservado para los namespaces. Aquí lo hacemos a propósito: El reporte lee las
    # métricas que produjo cada namespace. Silenciamos sólo esa advertencia.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="One or more dataset names contain")
        compare_node = Node(
            func=compare_models,
            # Un diccionario asocia cada argumento de la función con un dataset.
            inputs={
                "logistic_metrics": "logistic.classification_metrics",
                "random_forest_metrics": "random_forest.classification_metrics",
                "ranking_metric": "params:ranking_metric",
            },
            outputs="model_comparison",
            name="compare_models_node",
        )

    return Pipeline([compare_node], tags="reporting")

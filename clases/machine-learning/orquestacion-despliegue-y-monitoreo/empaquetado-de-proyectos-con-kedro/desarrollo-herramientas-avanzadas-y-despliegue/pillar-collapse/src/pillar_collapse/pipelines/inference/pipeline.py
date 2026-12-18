"""Pipeline de inferencia: Evalúa pilares nuevos con el bosque aleatorio entrenado."""

import warnings

from kedro.pipeline import Node, Pipeline

from ..data_processing.nodes import create_features
from .nodes import parse_new_pillars, score_pillars


def create_pipeline(**kwargs) -> Pipeline:
    # El último nodo lee el modelo que guardó el namespace random_forest, así que usa un
    # nombre con punto a propósito. Silenciamos sólo la advertencia de Kedro sobre esos
    # nombres.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="One or more dataset names contain")
        score_node = Node(
            func=score_pillars,
            inputs={
                "pillars": "new_pillars_features",
                "classifier": "random_forest.collapse_classifier",
                "features": "params:split_options.features",
                "location_columns": "params:location_columns",
                "priority_threshold": "params:priority_threshold",
            },
            outputs="risk_map",
            name="score_pillars_node",
        )

    return Pipeline(
        [
            Node(
                func=parse_new_pillars,
                inputs=["new_pillars", "params:id_column"],
                outputs="new_pillars_primary",
                name="parse_new_pillars_node",
            ),
            # Reutilizamos la misma función del entrenamiento, para que los pilares
            # nuevos reciban exactamente las mismas características derivadas.
            Node(
                func=create_features,
                inputs="new_pillars_primary",
                outputs="new_pillars_features",
                name="create_new_pillar_features_node",
            ),
            score_node,
        ],
        tags="inference",
    )

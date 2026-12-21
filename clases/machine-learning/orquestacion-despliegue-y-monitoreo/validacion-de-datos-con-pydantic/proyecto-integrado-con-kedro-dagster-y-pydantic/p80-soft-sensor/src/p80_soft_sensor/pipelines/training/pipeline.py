"""Pipeline de entrenamiento y evaluación del modelo."""

from kedro.pipeline import Node, Pipeline

from .nodes import evaluate_model, fit_p80_model, write_model_card


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=fit_p80_model,
                inputs=["training_days", "params:training"],
                outputs="p80_model",
                name="fit_p80_model_node",
            ),
            Node(
                func=evaluate_model,
                inputs=["p80_model", "training_days", "params:training"],
                outputs="model_evaluation",
                name="evaluate_model_node",
            ),
            Node(
                func=write_model_card,
                inputs=["p80_model", "model_evaluation", "training_days", "params:training"],
                outputs="model_card",
                name="write_model_card_node",
            ),
        ]
    )

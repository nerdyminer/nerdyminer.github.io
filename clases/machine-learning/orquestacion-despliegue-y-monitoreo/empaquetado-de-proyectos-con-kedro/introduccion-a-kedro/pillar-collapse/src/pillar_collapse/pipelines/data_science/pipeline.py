"""Pipeline de ciencia de datos: Separación, entrenamiento, evaluación y predicción."""

from kedro.pipeline import Node, Pipeline

from .nodes import evaluate_model, predict_collapse, split_data, train_model


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=split_data,
                inputs=["model_input_table", "params:model_options"],
                outputs=["X_train", "X_test", "y_train", "y_test"],
                name="split_data_node",
            ),
            Node(
                func=train_model,
                inputs=["X_train", "y_train", "params:model_options"],
                outputs="collapse_classifier",
                name="train_model_node",
            ),
            Node(
                func=evaluate_model,
                inputs=["collapse_classifier", "X_test", "y_test"],
                outputs="classification_metrics",
                name="evaluate_model_node",
            ),
            Node(
                func=predict_collapse,
                inputs=[
                    "collapse_classifier",
                    "X_test",
                    "y_test",
                    "model_input_table",
                    "params:location_columns",
                ],
                outputs="test_predictions",
                name="predict_collapse_node",
            ),
        ]
    )

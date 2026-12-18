"""Pipeline de ciencia de datos: Una partición compartida y un pipeline modular por modelo."""

from kedro.pipeline import Node, Pipeline

from .nodes import evaluate_model, predict_collapse, split_data, train_model

# Namespaces de los modelos que entrenamos con el mismo pipeline modular.
MODEL_NAMESPACES = ["logistic", "random_forest"]

# Datasets que todos los modelos comparten y que, por lo tanto, no llevan prefijo.
SHARED_INPUTS = {"X_train", "X_test", "y_train", "y_test", "model_input_table"}


def create_split_pipeline() -> Pipeline:
    """Construye el pipeline que separa los datos en entrenamiento y prueba."""
    return Pipeline(
        [
            Node(
                func=split_data,
                inputs=["model_input_table", "params:split_options"],
                outputs=["X_train", "X_test", "y_train", "y_test"],
                name="split_data_node",
            ),
        ],
        tags="split",
    )


def create_model_pipeline() -> Pipeline:
    """Construye el pipeline modular que entrena, evalúa y aplica un modelo."""
    return Pipeline(
        [
            Node(
                func=train_model,
                inputs=["X_train", "y_train", "params:model_options"],
                outputs="collapse_classifier",
                name="train_model_node",
                tags="training",
            ),
            Node(
                func=evaluate_model,
                inputs=["collapse_classifier", "X_test", "y_test"],
                outputs="classification_metrics",
                name="evaluate_model_node",
                tags="evaluation",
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
                tags="evaluation",
            ),
        ]
    )


def create_pipeline(**kwargs) -> Pipeline:
    # Instanciamos el pipeline modular una vez por modelo, cada una en su namespace.
    model_pipelines = [
        Pipeline(
            create_model_pipeline(),
            namespace=namespace_i,
            inputs=SHARED_INPUTS,
            parameters={"params:location_columns"},
        )
        for namespace_i in MODEL_NAMESPACES
    ]
    return create_split_pipeline() + sum(model_pipelines)

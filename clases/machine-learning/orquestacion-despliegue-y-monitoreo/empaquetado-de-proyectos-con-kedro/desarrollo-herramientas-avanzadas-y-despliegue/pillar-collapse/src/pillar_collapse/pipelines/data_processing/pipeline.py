"""Pipeline de procesamiento de datos: De la base geotécnica a la tabla de entrada."""

from kedro.pipeline import Node, Pipeline

from .nodes import create_features, prepare_pillars


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=prepare_pillars,
                inputs=["pillars_raw", "params:id_column"],
                outputs="pillars_primary",
                name="prepare_pillars_node",
            ),
            Node(
                func=create_features,
                inputs="pillars_primary",
                outputs="model_input_table",
                name="create_features_node",
            ),
        ],
        tags="preprocessing",
    )

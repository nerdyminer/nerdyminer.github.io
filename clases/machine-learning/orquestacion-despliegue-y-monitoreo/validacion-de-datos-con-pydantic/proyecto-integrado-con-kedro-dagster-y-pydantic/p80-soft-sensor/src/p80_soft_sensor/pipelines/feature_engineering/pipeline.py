"""Pipeline de ingeniería de variables."""

from kedro.pipeline import Node, Pipeline

from .nodes import build_blocks, build_labels, build_training_table


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=build_blocks,
                inputs=["grinding_hourly_valid", "params:features"],
                outputs="grinding_blocks",
                name="build_blocks_node",
            ),
            Node(
                func=build_labels,
                inputs=["p80_lab_valid", "params:labels"],
                outputs="p80_labels",
                name="build_labels_node",
            ),
            Node(
                func=build_training_table,
                inputs=["grinding_blocks", "p80_labels", "params:features"],
                outputs="training_days",
                name="build_training_table_node",
            ),
        ]
    )

"""Pipeline de inferencia."""

from kedro.pipeline import Node, Pipeline

from .nodes import estimate_p80


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=estimate_p80,
                inputs=["p80_model", "grinding_blocks"],
                outputs="p80_estimates",
                name="estimate_p80_node",
            ),
        ]
    )

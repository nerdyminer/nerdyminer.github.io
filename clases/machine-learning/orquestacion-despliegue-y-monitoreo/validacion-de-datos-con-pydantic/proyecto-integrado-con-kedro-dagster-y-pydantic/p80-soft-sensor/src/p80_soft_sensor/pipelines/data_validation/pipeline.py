"""Pipeline de validación de las fuentes de datos."""

from kedro.pipeline import Node, Pipeline

from .nodes import combine_rejections, validate_hourly, validate_lab


def create_pipeline(**kwargs) -> Pipeline:
    return Pipeline(
        [
            Node(
                func=validate_hourly,
                inputs="grinding_hourly_raw",
                outputs=["grinding_hourly_valid", "hourly_rejections"],
                name="validate_hourly_node",
            ),
            Node(
                func=validate_lab,
                inputs="p80_lab_files",
                outputs=["p80_lab_valid", "lab_rejections"],
                name="validate_lab_node",
            ),
            Node(
                func=combine_rejections,
                inputs=["hourly_rejections", "lab_rejections"],
                outputs="validation_rejections",
                name="combine_rejections_node",
            ),
        ]
    )

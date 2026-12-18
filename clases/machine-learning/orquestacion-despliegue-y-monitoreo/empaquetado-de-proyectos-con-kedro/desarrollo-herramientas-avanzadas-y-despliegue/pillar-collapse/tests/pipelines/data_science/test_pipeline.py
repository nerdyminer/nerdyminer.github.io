"""Pruebas de la estructura del pipeline de ciencia de datos."""

from pillar_collapse.pipelines.data_science.pipeline import (
    MODEL_NAMESPACES,
    create_pipeline,
)


def test_each_model_has_its_own_namespace():
    pipeline = create_pipeline()
    node_names = {node_i.name for node_i in pipeline.nodes}
    for namespace_i in MODEL_NAMESPACES:
        assert f"{namespace_i}.train_model_node" in node_names


def test_models_share_the_split():
    pipeline = create_pipeline()
    # La partición se calcula una sola vez y la consumen todos los modelos.
    split_nodes = [node_i for node_i in pipeline.nodes if "split" in node_i.tags]
    assert len(split_nodes) == 1
    assert "X_train" not in pipeline.inputs()


def test_parameters_follow_the_namespace():
    pipeline = create_pipeline()
    assert "params:logistic.model_options" in pipeline.inputs()
    assert "params:location_columns" in pipeline.inputs()

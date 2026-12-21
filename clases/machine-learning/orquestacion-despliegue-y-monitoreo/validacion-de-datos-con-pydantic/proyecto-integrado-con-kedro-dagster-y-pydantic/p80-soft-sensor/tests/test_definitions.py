"""Pruebas de las definiciones de Dagster."""

import dagster as dg

from p80_soft_sensor.definitions import defs
from p80_soft_sensor.defs.checks import beats_persistence


def test_definitions_load():
    definitions = defs()
    asset_keys = {key_i.to_user_string() for key_i in definitions.resolve_all_asset_keys()}
    assert asset_keys == {
        "validated_inputs",
        "model_features",
        "p80_model",
        "p80_estimates",
    }


def test_quality_gate_is_blocking():
    (spec,) = beats_persistence.check_specs
    assert spec.blocking


def test_lifecycle_job_exists():
    job = defs().resolve_job_def("p80_lifecycle_job")
    assert isinstance(job, dg.JobDefinition)

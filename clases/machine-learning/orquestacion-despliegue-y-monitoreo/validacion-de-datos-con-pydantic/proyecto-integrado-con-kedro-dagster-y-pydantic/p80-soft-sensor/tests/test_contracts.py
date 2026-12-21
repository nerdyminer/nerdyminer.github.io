"""Pruebas de los contratos de Pydantic."""

import math

import pytest
from pydantic import ValidationError

from p80_soft_sensor.contracts import (
    FeatureParams,
    HourlyReading,
    LabAssay,
    P80Estimate,
    TrainingParams,
)

READING = {
    "timestamp": "2018-04-02 10:00",
    "feed_tph": 2650.0,
    "sag_power_kw": 9800.0,
    "ball_mill_power_kw": 7900.0,
    "sag_solids_pct": 74.0,
    "cyclone_pressure_bar": 0.9,
    "pebbles_tph": 310.0,
    "sag_water_m3h": 880.0,
    "ore_bwi_kwh_t": math.nan,
    "ore_axb": 41.0,
}


def test_valid_reading_snaps_instrument_zero():
    reading = HourlyReading.model_validate({**READING, "pebbles_tph": -2.0})
    assert reading.pebbles_tph == 0.0
    assert reading.ore_bwi_kwh_t is None


def test_missing_reading_has_its_own_error():
    with pytest.raises(ValidationError) as error:
        HourlyReading.model_validate({**READING, "feed_tph": math.nan})
    assert error.value.errors()[0]["type"] == "missing_reading"


def test_feed_without_power_is_rejected():
    with pytest.raises(ValidationError) as error:
        HourlyReading.model_validate({**READING, "sag_power_kw": 0.0})
    assert error.value.errors()[0]["type"] == "feed_without_power"


def test_assay_in_millimetres_is_rejected():
    with pytest.raises(ValidationError) as error:
        LabAssay.model_validate({"sample_time": "2018-08-14 18:00", "p80_um": 0.262})
    assert error.value.errors()[0]["type"] == "greater_than"


def test_training_params_reject_unknown_keys_and_features():
    with pytest.raises(ValidationError) as error:
        TrainingParams.model_validate(
            {
                "test_start": "2018-04-01",
                "cv_split": 5,
                "l1_ratio": [0.5],
                "features": ["feed_tph", "sag_speed_rpm"],
            }
        )
    types = {error_i["type"] for error_i in error.value.errors()}
    assert types == {"missing", "extra_forbidden", "literal_error"}


def test_block_cannot_require_more_hours_than_it_has():
    with pytest.raises(ValidationError) as error:
        FeatureParams.model_validate(
            {
                "running_min_tph": 400,
                "block_h": 2,
                "min_running_h": 3,
                "day_end_h": 19,
                "min_blocks": 6,
            }
        )
    assert error.value.errors()[0]["type"] == "running_hours_exceed_block"


def test_estimate_outside_physical_range_is_rejected():
    with pytest.raises(ValidationError):
        P80Estimate.model_validate({"block_end": "2018-04-02 10:00", "p80_hat_um": 1200})

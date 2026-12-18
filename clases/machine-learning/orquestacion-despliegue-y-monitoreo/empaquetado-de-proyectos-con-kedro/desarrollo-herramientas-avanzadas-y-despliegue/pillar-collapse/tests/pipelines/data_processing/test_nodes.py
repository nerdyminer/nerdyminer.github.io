"""Pruebas unitarias de los nodos de procesamiento de datos."""

import numpy as np
import pandas as pd
import pytest

from pillar_collapse.pipelines.data_processing.nodes import (
    create_features,
    prepare_pillars,
)


@pytest.fixture
def pillars_raw():
    # Construimos una tabla mínima con dos pilares.
    return pd.DataFrame(
        {
            "id_pilar": [2, 1],
            "coord_z": [1263, 1263],
            "xy_shear_strain": [3.0, 0.0],
            "xz_shear_strain": [4.0, 0.0],
            "yz_shear_strain": [0.0, 2.0],
            "z_axis_pm_stress": [10.0, 20.0],
            "z_axis_tz_stress": [15.0, 20.0],
        }
    )


def test_prepare_pillars_drops_constant_columns(pillars_raw):
    result = prepare_pillars(pillars_raw, "id_pilar")
    assert "coord_z" not in result.columns
    assert result["pillar_id"].tolist() == [1, 2]


def test_prepare_pillars_rejects_duplicated_ids(pillars_raw):
    duplicated = pillars_raw.assign(id_pilar=[1, 1])
    with pytest.raises(ValueError):
        prepare_pillars(duplicated, "id_pilar")


def test_create_features(pillars_raw):
    result = create_features(prepare_pillars(pillars_raw, "id_pilar"))
    assert np.allclose(result["shear_strain_norm"], [2.0, 5.0])
    assert np.allclose(result["stress_amplification"], [1.0, 1.5])

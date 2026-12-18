"""Pruebas de los nodos de inferencia."""

import numpy as np
import pandas as pd
import pytest

from pillar_collapse.pipelines.inference.nodes import parse_new_pillars, score_pillars


class FixedProbabilityClassifier:
    """Clasificador de prueba que asigna a cada fila una probabilidad fijada de antemano."""

    def __init__(self, probabilities):
        self._probabilities = np.asarray(probabilities)

    def predict_proba(self, X):
        return np.column_stack([1 - self._probabilities, self._probabilities])


@pytest.fixture
def new_pillars():
    """Tres pilares nuevos con dos características y su ubicación."""
    return [
        {"id_pilar": 1, "coord_x": 0.0, "coord_y": 0.0, "area": 300.0, "seismic": 0.1},
        {"id_pilar": 2, "coord_x": 10.0, "coord_y": 0.0, "area": 250.0, "seismic": 0.9},
        {"id_pilar": 3, "coord_x": 20.0, "coord_y": 0.0, "area": 280.0, "seismic": 0.4},
    ]


def test_parse_accepts_records_and_keeps_constant_columns(new_pillars):
    """Una lista de diccionarios se convierte en tabla sin perder columnas constantes."""
    parsed = parse_new_pillars(new_pillars, id_column="id_pilar")
    assert isinstance(parsed, pd.DataFrame)
    assert "pillar_id" in parsed
    assert "coord_y" in parsed  # Vale 0 en los tres pilares y aun así se conserva.


def test_parse_rejects_repeated_ids(new_pillars):
    """Un identificador repetido produce un error claro."""
    with pytest.raises(ValueError, match="repetidos"):
        parse_new_pillars([*new_pillars, new_pillars[0]], id_column="id_pilar")


@pytest.mark.parametrize(
    ("threshold", "expected_high"),
    [(0.5, 1), (0.25, 2), (0.95, 0)],
)
def test_priority_depends_on_threshold(new_pillars, threshold, expected_high):
    """La cantidad de pilares prioritarios depende del umbral de probabilidad."""
    scored = score_pillars(
        parse_new_pillars(new_pillars, id_column="id_pilar"),
        FixedProbabilityClassifier([0.1, 0.9, 0.3]),
        features=["area", "seismic"],
        location_columns=["coord_x", "coord_y"],
        priority_threshold=threshold,
    )
    assert (scored["priority"] == "high").sum() == expected_high


def test_output_is_sorted_by_probability(new_pillars):
    """Los pilares salen ordenados de mayor a menor probabilidad de daño."""
    scored = score_pillars(
        parse_new_pillars(new_pillars, id_column="id_pilar"),
        FixedProbabilityClassifier([0.1, 0.9, 0.3]),
        features=["area", "seismic"],
        location_columns=["coord_x", "coord_y"],
        priority_threshold=0.5,
    )
    assert scored["pillar_id"].tolist() == [2, 3, 1]


def test_missing_feature_raises_error(new_pillars):
    """Si falta una característica, el error dice cuál."""
    with pytest.raises(ValueError, match="seismic_density"):
        score_pillars(
            parse_new_pillars(new_pillars, id_column="id_pilar"),
            FixedProbabilityClassifier([0.1, 0.9, 0.3]),
            features=["area", "seismic_density"],
            location_columns=["coord_x", "coord_y"],
            priority_threshold=0.5,
        )

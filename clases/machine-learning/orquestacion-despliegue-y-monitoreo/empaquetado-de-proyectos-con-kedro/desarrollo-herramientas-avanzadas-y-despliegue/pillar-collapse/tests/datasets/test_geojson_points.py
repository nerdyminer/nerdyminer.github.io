"""Pruebas del dataset GeoJSONPointsDataset."""

import json

import pandas as pd
import pytest
from kedro.io import DatasetError

from pillar_collapse.datasets import GeoJSONPointsDataset


@pytest.fixture
def risk_table():
    """Tabla pequeña de pilares con coordenadas y dos propiedades."""
    return pd.DataFrame(
        {
            "pillar_id": [10, 20],
            "coord_x": [100.5, 130.0],
            "coord_y": [40.0, 55.5],
            "collapse_proba": [0.81, 0.12],
        }
    )


def test_save_and_load_roundtrip(tmp_path, risk_table):
    """Guardar y volver a leer entrega la misma tabla."""
    dataset = GeoJSONPointsDataset(
        filepath=str(tmp_path / "risk_map.geojson"),
        x_column="coord_x",
        y_column="coord_y",
    )
    dataset.save(risk_table)
    reloaded = dataset.load()

    pd.testing.assert_frame_equal(reloaded[risk_table.columns], risk_table)


def test_saved_file_is_valid_geojson(tmp_path, risk_table):
    """El archivo escrito es una colección GeoJSON con un punto por pilar."""
    filepath = tmp_path / "risk_map.geojson"
    GeoJSONPointsDataset(str(filepath), x_column="coord_x", y_column="coord_y").save(
        risk_table
    )
    collection = json.loads(filepath.read_text(encoding="utf-8"))

    assert collection["type"] == "FeatureCollection"
    assert len(collection["features"]) == len(risk_table)
    assert collection["features"][0]["geometry"] == {
        "type": "Point",
        "coordinates": [100.5, 40.0],
    }


def test_exists(tmp_path, risk_table):
    """El dataset informa si su archivo ya fue escrito."""
    dataset = GeoJSONPointsDataset(
        str(tmp_path / "risk_map.geojson"),
        x_column="coord_x",
        y_column="coord_y",
    )
    assert not dataset.exists()
    dataset.save(risk_table)
    assert dataset.exists()


def test_missing_coordinates_raise_error(tmp_path, risk_table):
    """Una tabla sin las columnas de coordenadas produce un error claro."""
    dataset = GeoJSONPointsDataset(
        str(tmp_path / "risk_map.geojson"),
        x_column="east",
        y_column="north",
    )
    with pytest.raises(DatasetError, match="Faltan las columnas de coordenadas"):
        dataset.save(risk_table)

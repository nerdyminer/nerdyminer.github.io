"""Dataset que guarda una tabla de puntos como un mapa GeoJSON.

GeoJSON es un formato de texto, basado en JSON, que describe objetos geográficos. Lo
leen sin conversiones los programas de sistemas de información geográfica (SIG) y la
mayoría del software de planificación minera, así que es una buena forma de entregar
un mapa de riesgo al área de geomecánica.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import PurePosixPath
from typing import Any

import fsspec
import pandas as pd
from kedro.io import AbstractDataset, DatasetError
from kedro.io.core import get_filepath_str, get_protocol_and_path


class GeoJSONPointsDataset(AbstractDataset[pd.DataFrame, pd.DataFrame]):
    """Lee y escribe una tabla de puntos como una colección de objetos GeoJSON.

    Cada fila de la tabla se convierte en un objeto de tipo `Point`, cuyas coordenadas
    salen de dos columnas, y el resto de las columnas pasan a ser sus propiedades.

    Ejemplo de entrada en catalog.yml:

        risk_map:
          type: pillar_collapse.datasets.GeoJSONPointsDataset
          filepath: data/07_model_output/risk_map.geojson
          x_column: coord_x
          y_column: coord_y
    """

    # Kedro crea los datasets con argumentos con nombre, tomados del catálogo, así que
    # un dataset con varias opciones no es un problema de diseño: Desactivamos el aviso
    # de ruff sobre la cantidad de argumentos sólo en esta línea.
    def __init__(  # noqa: PLR0913
        self,
        filepath: str,
        *,
        x_column: str = "x",
        y_column: str = "y",
        crs: str | None = None,
        fs_args: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Crea el dataset.

        Parámetros:
            filepath: Ruta del archivo. Puede ser local o remota, por ejemplo
                `s3://bucket/risk_map.geojson`, gracias a fsspec.
            x_column: Columna con la coordenada X (este) de cada punto.
            y_column: Columna con la coordenada Y (norte) de cada punto.
            crs: Sistema de referencia de coordenadas, por ejemplo `EPSG:32719`. Si es
                `None`, se asume un sistema local de la mina y no se declara.
            fs_args: Argumentos para el sistema de archivos de fsspec, por ejemplo
                credenciales de un almacenamiento en la nube.
            metadata: Información libre para otras herramientas, como Kedro-Viz.
        """
        protocol, path = get_protocol_and_path(filepath)
        self._protocol = protocol
        self._filepath = PurePosixPath(path)
        self._fs = fsspec.filesystem(protocol, **deepcopy(fs_args or {}))
        self._x_column = x_column
        self._y_column = y_column
        self._crs = crs
        self.metadata = metadata

    def load(self) -> pd.DataFrame:
        """Lee el archivo GeoJSON y retorna una tabla con una fila por punto."""
        load_path = get_filepath_str(self._filepath, self._protocol)
        with self._fs.open(load_path, mode="r", encoding="utf-8") as file:
            collection = json.load(file)

        # Cada objeto aporta sus propiedades y sus dos coordenadas.
        rows = [
            {
                **feature_i["properties"],
                self._x_column: feature_i["geometry"]["coordinates"][0],
                self._y_column: feature_i["geometry"]["coordinates"][1],
            }
            for feature_i in collection["features"]
        ]
        return pd.DataFrame(rows)

    def save(self, data: pd.DataFrame) -> None:
        """Convierte la tabla en una colección GeoJSON y la escribe en el archivo."""
        # Verificamos que existan las columnas de coordenadas.
        missing = {self._x_column, self._y_column} - set(data.columns)
        if missing:
            raise DatasetError(f"Faltan las columnas de coordenadas {sorted(missing)}.")

        # Las propiedades son todas las columnas que no son coordenadas.
        properties = data.drop(columns=[self._x_column, self._y_column])
        coordinates = data[[self._x_column, self._y_column]].to_numpy()

        # Pasamos por JSON para convertir los tipos de Numpy en tipos de Python.
        records = json.loads(properties.to_json(orient="records"))
        collection = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [float(xy_i[0]), float(xy_i[1])],
                    },
                    "properties": record_i,
                }
                for xy_i, record_i in zip(coordinates, records, strict=True)
            ],
        }
        if self._crs is not None:
            collection["crs"] = {"type": "name", "properties": {"name": self._crs}}

        # Creamos la carpeta si no existe y escribimos el archivo.
        save_path = get_filepath_str(self._filepath, self._protocol)
        self._fs.makedirs(str(self._filepath.parent), exist_ok=True)
        with self._fs.open(save_path, mode="w", encoding="utf-8") as file:
            json.dump(collection, file, ensure_ascii=False, indent=2)

    def _exists(self) -> bool:
        """Indica si el archivo ya existe, para que Kedro pueda saltar nodos."""
        return self._fs.exists(get_filepath_str(self._filepath, self._protocol))

    def _describe(self) -> dict[str, Any]:
        """Describe el dataset en los mensajes de Kedro y en sus errores."""
        return {
            "filepath": str(self._filepath),
            "protocol": self._protocol,
            "x_column": self._x_column,
            "y_column": self._y_column,
            "crs": self._crs,
        }

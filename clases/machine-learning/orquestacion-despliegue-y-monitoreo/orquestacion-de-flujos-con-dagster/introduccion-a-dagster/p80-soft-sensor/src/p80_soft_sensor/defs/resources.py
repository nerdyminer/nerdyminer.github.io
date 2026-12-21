"""Recursos del proyecto: Las fuentes de datos de planta y el administrador de I/O."""

import pickle
from pathlib import Path

import dagster as dg
import pandas as pd


class PlantDataResource(dg.ConfigurableResource):
    """
    Acceso a las fuentes de datos de la planta.

    En operación, este recurso consultaría el historizador de procesos y el sistema del
    laboratorio. En el proyecto de ejemplo, ambos se reemplazan por dos archivos CSV.
    """

    data_dir: str

    def read_hourly(self) -> pd.DataFrame:
        """Lee las señales horarias de molienda, indexadas por su marca de tiempo."""
        return pd.read_csv(
            Path(self.data_dir) / "grinding_hourly.csv",
            parse_dates=["timestamp"],
            index_col="timestamp",
        )

    def read_lab(self) -> pd.DataFrame:
        """Lee los ensayos diarios de P80 del laboratorio."""
        return pd.read_csv(
            Path(self.data_dir) / "p80_lab_daily.csv",
            parse_dates=["sample_time"],
        )


class LocalPickleIOManager(dg.ConfigurableIOManager):
    """
    Guarda el valor de cada asset en un archivo pickle dentro de `base_dir`.

    El nombre del archivo es la clave del asset, así que cada asset tiene un único archivo, que
    se reemplaza en cada materialización.
    """

    base_dir: str

    def _path(self, context) -> Path:
        # Construimos la ruta a partir de la clave del asset.
        return Path(self.base_dir) / f"{'_'.join(context.asset_key.path)}.pkl"

    def handle_output(self, context: dg.OutputContext, obj) -> None:
        # Guardamos el valor que retornó el asset.
        path = self._path(context)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(obj))

        # Registramos la ruta y, si es una tabla, su número de filas.
        metadata = {"path": dg.MetadataValue.path(str(path))}
        if isinstance(obj, pd.DataFrame):
            metadata["rows"] = len(obj)
        context.add_output_metadata(metadata)

    def load_input(self, context: dg.InputContext):
        # Leemos el valor que guardó el asset del que dependemos.
        return pickle.loads(self._path(context.upstream_output).read_bytes())


@dg.definitions
def resources() -> dg.Definitions:
    """Registra los recursos con las claves que usan los assets."""
    return dg.Definitions(
        resources={
            "plant_data": PlantDataResource(data_dir="data/raw"),
            "io_manager": LocalPickleIOManager(base_dir="data/storage"),
        }
    )

"""Recursos del proyecto: El historizador, la carpeta del laboratorio y el I/O manager."""

import pickle
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import dagster as dg
import pandas as pd


class HistorianResource(dg.ConfigurableResource):
    """
    Acceso al historizador de procesos de la planta.

    En operación, este recurso consultaría un historizador tipo PI. En el proyecto de ejemplo,
    lo emulamos con una base SQLite que contiene la tabla `grinding_hourly`.
    """

    db_path: str

    def read_window(self, start: datetime, end: datetime) -> pd.DataFrame:
        """Lee las señales horarias con marca de tiempo en el intervalo [start, end)."""
        query = (
            "SELECT * FROM grinding_hourly "
            "WHERE timestamp >= ? AND timestamp < ? "
            "ORDER BY timestamp"
        )
        # Abrimos la base en modo de sólo lectura: El proyecto nunca escribe en el
        # historizador, y una ruta equivocada produce un error en vez de una base vacía.
        uri = f"{Path(self.db_path).resolve().as_uri()}?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            return pd.read_sql(
                query,
                connection,
                params=(f"{start:%Y-%m-%d %H:%M}", f"{end:%Y-%m-%d %H:%M}"),
                parse_dates=["timestamp"],
                index_col="timestamp",
            )


class LabLandingResource(dg.ConfigurableResource):
    """
    Carpeta donde el laboratorio deja un archivo CSV por cada ensayo diario de P80.

    El nombre de cada archivo es la fecha del ensayo, por ejemplo `2018-08-01.csv`.
    """

    landing_dir: str

    def list_files(self) -> list[Path]:
        """Lista los archivos de ensayos, ordenados por nombre."""
        return sorted(Path(self.landing_dir).glob("*.csv"))

    def read_all(self) -> pd.DataFrame:
        """Lee y concatena todos los ensayos disponibles."""
        frames = [
            pd.read_csv(path_i, parse_dates=["sample_time"])
            for path_i in self.list_files()
        ]
        return pd.concat(frames, ignore_index=True).sort_values("sample_time")


class PartitionedPickleIOManager(dg.ConfigurableIOManager):
    """
    Guarda el valor de cada asset en archivos pickle dentro de `base_dir`.

    Un asset sin particiones se guarda en un único archivo. Un asset particionado entrega un
    diccionario `{clave de partición: valor}` y se guarda en un archivo por partición, dentro
    de una carpeta con el nombre del asset. Al leerlo, el I/O manager entrega el mismo tipo de
    diccionario, con las particiones que pide el asset que lo consume. Las salidas de las ops,
    que no son assets, se guardan en la carpeta `ops`, con el nombre del paso y de la salida.
    """

    base_dir: str

    def _asset_dir(self, asset_key: dg.AssetKey) -> Path:
        # Construimos la carpeta del asset a partir de su clave.
        return Path(self.base_dir) / "_".join(asset_key.path)

    def _op_path(self, step_key: str, output_name: str) -> Path:
        # Construimos el archivo de la salida de una op a partir de su paso y su nombre.
        return Path(self.base_dir) / "ops" / f"{step_key}.{output_name}.pkl"

    def handle_output(self, context: dg.OutputContext, obj) -> None:
        # La salida de una op se guarda en su propio archivo.
        if not context.has_asset_key:
            path = self._op_path(context.step_key, context.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pickle.dumps(obj))
            return

        # Un asset sin particiones se guarda completo en un solo archivo.
        if not context.has_asset_partitions:
            path = self._asset_dir(context.asset_key).with_suffix(".pkl")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(pickle.dumps(obj))
            context.add_output_metadata({"path": dg.MetadataValue.path(str(path))})
            return

        # Un asset particionado debe entregar exactamente las particiones de la corrida.
        expected = set(context.asset_partition_keys)
        if set(obj) != expected:
            raise ValueError(
                f"{context.asset_key.to_user_string()} entregó las particiones "
                f"{sorted(obj)[:3]}..., pero la corrida pidió {sorted(expected)[:3]}..."
            )

        # Guardamos un archivo por partición.
        folder = self._asset_dir(context.asset_key)
        folder.mkdir(parents=True, exist_ok=True)
        for key_i, value_i in obj.items():
            (folder / f"{key_i}.pkl").write_bytes(pickle.dumps(value_i))
        context.add_output_metadata({"partitions_written": len(obj)})

    def load_input(self, context: dg.InputContext):
        # La salida de una op se lee desde su propio archivo.
        upstream = context.upstream_output
        if not upstream.has_asset_key:
            return pickle.loads(
                self._op_path(upstream.step_key, upstream.name).read_bytes()
            )

        # Un asset sin particiones se lee desde su único archivo.
        upstream_key = upstream.asset_key
        if not context.has_asset_partitions:
            path = self._asset_dir(upstream_key).with_suffix(".pkl")
            return pickle.loads(path.read_bytes())

        # Un asset particionado se lee como diccionario, omitiendo las particiones que aún no
        # se han materializado.
        folder = self._asset_dir(upstream_key)
        values = {}
        for key_i in context.asset_partition_keys:
            path_i = folder / f"{key_i}.pkl"
            if path_i.exists():
                values[key_i] = pickle.loads(path_i.read_bytes())
        missing = len(context.asset_partition_keys) - len(values)
        if missing:
            context.log.warning(
                f"Faltan {missing} particiones de {upstream_key.to_user_string()}."
            )
        return values


@dg.definitions
def resources() -> dg.Definitions:
    """Registra los recursos con las claves que usan los assets."""
    return dg.Definitions(
        resources={
            "historian": HistorianResource(db_path=dg.EnvVar("P80_HISTORIAN_DB")),
            "lab_landing": LabLandingResource(landing_dir=dg.EnvVar("P80_LAB_LANDING")),
            "io_manager": PartitionedPickleIOManager(base_dir="data/storage"),
        }
    )

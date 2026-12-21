"""Pruebas del I/O manager particionado y del sensor de archivos del laboratorio."""

import dagster as dg

from p80_soft_sensor.defs.resources import (
    LabLandingResource,
    PartitionedPickleIOManager,
)
from p80_soft_sensor.defs.sensors import lab_file_sensor

# Alimentación de prueba, en t/h.
FEED_TPH = 2000.0


def test_partitioned_io_manager_round_trip(tmp_path):
    """Un asset particionado se guarda por partición y se lee como diccionario."""
    days = dg.StaticPartitionsDefinition(["2018-08-01", "2018-08-02"])

    @dg.asset(partitions_def=days)
    def daily_feed(context: dg.AssetExecutionContext) -> dict[str, float]:
        return {key_i: FEED_TPH for key_i in context.partition_keys}

    @dg.asset
    def feed_days(daily_feed: dict[str, float]) -> int:
        return len(daily_feed)

    # Materializamos las dos particiones y, después, el asset que las reúne.
    resources = {"io_manager": PartitionedPickleIOManager(base_dir=str(tmp_path))}
    for key_i in ["2018-08-01", "2018-08-02"]:
        dg.materialize([daily_feed], partition_key=key_i, resources=resources)
    result = dg.materialize(
        [daily_feed, feed_days],
        selection=[feed_days],
        resources=resources,
    )

    # Cada partición quedó en su archivo y el asset final recibió ambas.
    assert sorted(path_i.name for path_i in (tmp_path / "daily_feed").iterdir()) == [
        "2018-08-01.pkl",
        "2018-08-02.pkl",
    ]
    assert result.output_for_node("feed_days") == len(days.get_partition_keys())


def test_lab_file_sensor_only_requests_new_files(tmp_path):
    """El sensor pide una corrida sólo cuando aparecen archivos posteriores al cursor."""
    landing = LabLandingResource(landing_dir=str(tmp_path))
    (tmp_path / "2018-08-01.csv").write_text(
        "sample_time,p80_um\n2018-08-01 18:00,250\n"
    )

    # La primera evaluación encuentra el archivo y avanza el cursor.
    context = dg.build_sensor_context(resources={"lab_landing": landing})
    first = lab_file_sensor(context)
    assert len(first.run_requests) == 1

    # La segunda evaluación, con el cursor nuevo, no encuentra nada.
    context = dg.build_sensor_context(
        cursor=first.cursor,
        resources={"lab_landing": landing},
    )
    second = lab_file_sensor(context)
    assert isinstance(second, dg.SkipReason)

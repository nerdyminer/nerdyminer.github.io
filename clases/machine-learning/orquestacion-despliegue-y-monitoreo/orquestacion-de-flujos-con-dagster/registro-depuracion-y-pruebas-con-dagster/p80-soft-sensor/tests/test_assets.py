"""Pruebas unitarias de los assets, las ops y la configuración del sensor virtual de P80."""

import json
from datetime import datetime

import dagster as dg
import pandas as pd
import pydantic
import pytest

from p80_soft_sensor.defs.ingestion import grinding_hourly
from p80_soft_sensor.defs.jobs import daily_ingest_job
from p80_soft_sensor.defs.processing import ProcessingConfig, grinding_blocks
from p80_soft_sensor.defs.reporting import (
    ModelCardConfig,
    model_card_job,
    read_model_metadata,
    write_model_card,
)
from p80_soft_sensor.defs.resources import HistorianResource, PartitionedPickleIOManager

# Día de prueba, con la forma de una clave de partición.
DAY = "2018-07-31"

# Horas de un día y bloques de 2 h de un día completo de operación.
HOURS_PER_DAY = 24
BLOCKS_PER_DAY = 12

# Días de entrenamiento que registra la ficha de prueba.
TRAIN_DAYS = 597


def make_hourly(day: str, feed_tph: float = 2000.0) -> pd.DataFrame:
    """Construye 24 horas de señales constantes para el día `day`."""
    index = pd.date_range(day, periods=HOURS_PER_DAY, freq="h", name="timestamp")
    signals = {
        "feed_tph": feed_tph,
        "sag_power_kw": 8000.0,
        "ball_mill_power_kw": 9000.0,
        "sag_solids_pct": 72.0,
        "cyclone_pressure_bar": 0.8,
        "pebbles_tph": 300.0,
        "sag_water_m3h": 600.0,
        "ore_bwi_kwh_t": 12.0,
        "ore_axb": 55.0,
    }
    return pd.DataFrame(signals, index=index)


class FakeHistorianResource(HistorianResource):
    """Historizador de prueba: Entrega señales constantes, sin leer ninguna base de datos."""

    db_path: str = "sin base de datos"

    def read_window(self, start: datetime, end: datetime) -> pd.DataFrame:
        days = pd.date_range(start, end, freq="D", inclusive="left")
        return pd.concat([make_hourly(f"{day_i:%Y-%m-%d}") for day_i in days])


def test_grinding_hourly_reads_the_partition_window():
    """El asset lee del historizador exactamente las 24 horas de su partición."""
    # Invocamos el asset como una función, con un contexto de prueba para la partición.
    context = dg.build_asset_context(partition_key=DAY)
    values = grinding_hourly(context, historian=FakeHistorianResource())

    # La partición contiene las horas de 00:00 a 23:00 del día, y nada del día siguiente.
    assert list(values) == [DAY]
    assert len(values[DAY]) == HOURS_PER_DAY
    assert values[DAY].index.min() == pd.Timestamp(f"{DAY} 00:00")
    assert values[DAY].index.max() == pd.Timestamp(f"{DAY} 23:00")


def test_grinding_blocks_tolerates_a_stopped_day():
    """Un día con el molino detenido produce una tabla vacía, no una excepción."""
    hourly = {
        DAY: make_hourly(DAY),
        "2018-08-01": make_hourly("2018-08-01", feed_tph=0.0),
    }
    context = dg.build_asset_context()
    values = grinding_blocks(context, ProcessingConfig(), grinding_hourly=hourly)
    assert len(values[DAY]) == BLOCKS_PER_DAY
    assert values["2018-08-01"].empty


def test_processing_config_rejects_invalid_values():
    """La configuración valida sus tipos antes de que corra ningún asset."""
    with pytest.raises(pydantic.ValidationError, match="block_h"):
        ProcessingConfig(block_h="dos")


def test_model_card_job_config_is_valid():
    """El job de la ficha acepta su carpeta de reportes y rechaza un campo desconocido."""
    run_config = {"ops": {"write_model_card": {"config": {"report_dir": "reportes"}}}}
    assert dg.validate_run_config(model_card_job, run_config)

    run_config["ops"]["write_model_card"]["config"]["report_folder"] = "reportes"
    with pytest.raises(dg.DagsterInvalidConfigError):
        dg.validate_run_config(model_card_job, run_config)


def test_model_card_ops(tmp_path):
    """Las ops leen los metadatos registrados en la instancia y escriben la ficha."""
    instance = dg.DagsterInstance.ephemeral()
    instance.report_runless_asset_event(
        dg.AssetMaterialization("p80_model", metadata={"train_days": TRAIN_DAYS})
    )

    # Probamos cada op por separado, con un contexto de prueba.
    metadata = read_model_metadata(dg.build_op_context(instance=instance))
    assert metadata == {"p80_model": {"train_days": TRAIN_DAYS}}

    write_model_card(
        dg.build_op_context(),
        config=ModelCardConfig(report_dir=str(tmp_path)),
        metadata=metadata,
    )
    card = json.loads((tmp_path / "p80_model_card.json").read_text(encoding="utf-8"))
    assert card["p80_model"]["train_days"] == TRAIN_DAYS


def test_daily_ingest_job_runs_one_partition(tmp_path):
    """El job diario materializa una partición con un historizador de prueba."""
    defs = dg.Definitions(
        assets=[grinding_hourly, grinding_blocks],
        jobs=[daily_ingest_job],
        resources={
            "historian": FakeHistorianResource(),
            "io_manager": PartitionedPickleIOManager(base_dir=str(tmp_path)),
        },
    )
    result = defs.resolve_job_def("daily_ingest_job").execute_in_process(
        partition_key=DAY
    )
    assert result.success
    assert (tmp_path / "grinding_blocks" / f"{DAY}.pkl").exists()

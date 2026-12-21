"""Pruebas unitarias de la lógica del sensor virtual de P80."""

import pandas as pd

from p80_soft_sensor import soft_sensor


def test_block_end_assignment():
    """La hora que comienza a las 06:00 pertenece al bloque que termina a las 08:00."""
    index = pd.date_range("2016-01-01 05:00", periods=4, freq="h")
    hourly = pd.DataFrame(
        {
            "feed_tph": [2000.0, 2000.0, 2000.0, 2000.0],
            "sag_power_kw": [8000.0, 8000.0, 8000.0, 8000.0],
            "ball_mill_power_kw": [9000.0, 9000.0, 9000.0, 9000.0],
            "sag_solids_pct": [72.0, 72.0, 72.0, 72.0],
            "cyclone_pressure_bar": [0.8, 0.8, 0.8, 0.8],
            "pebbles_tph": [300.0, 300.0, 300.0, 300.0],
            "sag_water_m3h": [600.0, 600.0, 600.0, 600.0],
            "ore_bwi_kwh_t": [12.0, 12.0, 12.0, 12.0],
            "ore_axb": [55.0, 55.0, 55.0, 55.0],
        },
        index=index,
    )
    features = soft_sensor.hourly_features(hourly, running_min_tph=400.0)
    blocks = soft_sensor.block_means(features, block_h=2, min_running_h=2)
    assert list(blocks.index) == [pd.Timestamp("2016-01-01 08:00")]
    expected_sag_kwh_t = 8000.0 / 2000.0
    assert blocks["sag_kwh_t"].iloc[0] == expected_sag_kwh_t


def test_stopped_hours_are_excluded():
    """Las horas con el molino detenido no aportan a las variables."""
    index = pd.date_range("2016-01-01 00:00", periods=2, freq="h")
    hourly = pd.DataFrame(
        {
            "feed_tph": [2000.0, 10.0],
            "sag_power_kw": [8000.0, 50.0],
            "ball_mill_power_kw": [9000.0, 50.0],
            "sag_solids_pct": [72.0, 0.0],
            "cyclone_pressure_bar": [0.8, 0.0],
            "pebbles_tph": [300.0, 0.0],
            "sag_water_m3h": [600.0, 0.0],
            "ore_bwi_kwh_t": [12.0, 12.0],
            "ore_axb": [55.0, 55.0],
        },
        index=index,
    )
    features = soft_sensor.hourly_features(hourly, running_min_tph=400.0)
    assert features["running"].tolist() == [True, False]
    assert features["feed_tph"].isna().tolist() == [False, True]


def test_clean_labels_flags_typos_and_artefacts():
    """Un error de digitación y el artefacto recurrente quedan marcados, no borrados."""
    lab = pd.DataFrame(
        {
            "sample_time": pd.to_datetime(
                ["2016-03-10 18:00", "2016-03-11 18:00", "2016-03-12 18:00"]
            ),
            "p80_um": [270.0, 360.0, 25973.4],
        }
    )
    labels = soft_sensor.clean_labels(lab, [100.0, 550.0], [11, 16], 340.0)
    assert labels["status"].tolist() == [
        "válido",
        "artefacto recurrente",
        "fuera de rango",
    ]


def test_production_day_closes_at_19():
    """Un bloque que termina a las 20:00 ya pertenece al día de producción siguiente."""
    ends = pd.DatetimeIndex(["2016-01-01 18:00", "2016-01-01 20:00"])
    days = soft_sensor.production_day(ends, day_end_h=19)
    assert list(days) == [pd.Timestamp("2016-01-01"), pd.Timestamp("2016-01-02")]

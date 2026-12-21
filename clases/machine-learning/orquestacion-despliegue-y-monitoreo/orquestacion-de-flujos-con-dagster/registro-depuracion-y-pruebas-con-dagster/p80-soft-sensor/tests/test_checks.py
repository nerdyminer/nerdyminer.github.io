"""Pruebas de los chequeos de calidad y del contrato de datos del laboratorio."""

import pandas as pd

from p80_soft_sensor.defs.checks import discarded_labels_share, one_sample_per_day
from p80_soft_sensor.defs.contracts import (
    compare_with_contract,
    lab_assays_contract,
    load_contract,
)


def make_assays(**columns) -> pd.DataFrame:
    """Construye tres ensayos diarios con las columnas indicadas."""
    sample_time = pd.to_datetime(
        ["2018-08-01 18:00", "2018-08-02 18:00", "2018-08-03 18:00"]
    )
    return pd.DataFrame({"sample_time": sample_time, **columns})


def test_contract_accepts_the_agreed_format():
    """Los ensayos con las columnas y tipos acordados no violan el contrato."""
    assays = make_assays(p80_um=[231.0, 245.0, 228.0])
    result = lab_assays_contract(assays)
    assert result.passed


def test_contract_detects_a_unit_change():
    """Un cambio de micrones a milímetros aparece como una columna faltante y otra extra."""
    assays = make_assays(p80_mm=[0.231, 0.245, 0.228])
    violations = compare_with_contract(assays, load_contract("p80_lab_assays"))
    assert violations["missing_columns"] == ["p80_um"]
    assert violations["extra_columns"] == ["p80_mm"]
    assert not lab_assays_contract(assays).passed


def test_contract_detects_text_values():
    """Un P80 escrito con coma decimal llega como texto y viola el tipo acordado."""
    assays = make_assays(p80_um=["231,0", "245,0", "228,0"])
    violations = compare_with_contract(assays, load_contract("p80_lab_assays"))
    assert list(violations["type_mismatches"]) == ["p80_um"]


def test_one_sample_per_day_detects_duplicates():
    """Dos ensayos el mismo día hacen fallar el chequeo bloqueante."""
    assays = pd.DataFrame(
        {
            "sample_time": pd.to_datetime(["2018-08-01 18:00", "2018-08-01 19:30"]),
            "p80_um": [231.0, 233.0],
        }
    )
    result = one_sample_per_day(assays)
    assert not result.passed
    assert result.metadata["duplicated_days"].value == 1


def test_discarded_share_is_a_warning():
    """Descartar muchos ensayos produce una advertencia, no un error."""
    labels = pd.DataFrame({"status": ["válido", "fuera de rango", "fuera de rango"]})
    result = discarded_labels_share(labels)
    assert not result.passed
    assert result.severity.value == "WARN"

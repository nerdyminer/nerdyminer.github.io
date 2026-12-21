"""Contratos de datos: Lo que el proyecto espera recibir de cada fuente externa."""

from pathlib import Path

import dagster as dg
import pandas as pd
import yaml

# Carpeta con los contratos, un archivo YAML por fuente.
CONTRACTS_DIR = Path(__file__).parent / "contracts"

# Tipos lógicos que puede declarar un contrato, con la función de Pandas que los reconoce. El
# contrato describe qué significa cada columna, no cómo la guarda Pandas por dentro: Una
# fecha puede tener resolución de nanosegundos o de microsegundos y seguir siendo una fecha.
LOGICAL_TYPES = {
    "datetime": pd.api.types.is_datetime64_any_dtype,
    "float": pd.api.types.is_float_dtype,
    "integer": pd.api.types.is_integer_dtype,
    "string": pd.api.types.is_string_dtype,
}


def load_contract(name: str) -> dict:
    """Lee el contrato de datos `name` desde la carpeta de contratos."""
    path = CONTRACTS_DIR / f"{name}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def compare_with_contract(table: pd.DataFrame, contract: dict) -> dict:
    """
    Compara una tabla con su contrato de datos.

    Parámetros:
        table: Tabla recibida de la fuente.
        contract: Contrato leído con `load_contract()`.

    Retorna:
        Un diccionario con las columnas faltantes, las columnas que el contrato no declara,
        las columnas con un tipo distinto del acordado y las columnas obligatorias con `NaN`.
    """
    expected = contract["columns"]
    actual = [str(name_i) for name_i in table.columns]
    required = [name_i for name_i, spec_i in expected.items() if spec_i["required"]]
    return {
        "missing_columns": sorted(set(required) - set(actual)),
        "extra_columns": sorted(set(actual) - set(expected)),
        "type_mismatches": {
            name_i: f"{table[name_i].dtype} (se esperaba {spec_i['type']})"
            for name_i, spec_i in expected.items()
            if name_i in actual and not LOGICAL_TYPES[spec_i["type"]](table[name_i])
        },
        "null_required": {
            name_i: int(table[name_i].isna().sum())
            for name_i in required
            if name_i in actual and table[name_i].isna().any()
        },
    }


@dg.asset_check(
    asset="p80_lab_assays",
    blocking=True,
    description="Los ensayos cumplen el contrato de datos acordado con el laboratorio.",
)
def lab_assays_contract(p80_lab_assays: pd.DataFrame) -> dg.AssetCheckResult:
    """Bloquea la etiqueta si los ensayos no tienen las columnas y tipos del contrato."""
    contract = load_contract("p80_lab_assays")
    violations = compare_with_contract(p80_lab_assays, contract)
    return dg.AssetCheckResult(
        passed=not any(violations.values()),
        metadata={
            "contract_version": contract["version"],
            **{
                name_i: dg.MetadataValue.json(value_i)
                for name_i, value_i in violations.items()
            },
        },
    )


# Chequeo que compara el esquema de cada materialización con el de la anterior y falla si
# aparece, desaparece o cambia de tipo alguna columna.
schema_change_checks = dg.build_column_schema_change_checks(
    assets=["p80_lab_assays"],
    severity=dg.AssetCheckSeverity.WARN,
)

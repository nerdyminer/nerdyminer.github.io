"""Nodos de validación: Hacen cumplir los contratos de entrada en el borde del proyecto."""

import logging
from collections.abc import Callable

import pandas as pd
from pydantic import BaseModel, ValidationError

from p80_soft_sensor.contracts import HourlyReading, LabAssay

logger = logging.getLogger(__name__)

# Columnas del reporte de rechazos, también cuando una fuente no rechaza nada.
REJECTION_COLUMNS = ["source", "record", "field", "error_type", "message", "input"]


def _validate_records(
    records: list[dict],
    contract: type[BaseModel],
    source: str,
    record_ids: list[str],
) -> tuple[list[dict], list[dict]]:
    """
    Valida una lista de registros con un contrato y separa los válidos de los rechazados.

    Parámetros:
        records: Registros como diccionarios, uno por fila.
        contract: Modelo de Pydantic que define el contrato.
        source: Nombre de la fuente, para el reporte de rechazos.
        record_ids: Identificador legible de cada registro, en el mismo orden.

    Retorna:
        Los registros válidos, ya convertidos por el contrato, y una fila por registro
        rechazado con el primer error que encontró Pydantic.
    """
    valid, rejected = [], []
    for record_i, id_i in zip(records, record_ids, strict=True):
        try:
            valid.append(contract.model_validate(record_i).model_dump())
        except ValidationError as error:
            first_i = error.errors()[0]
            rejected.append(
                {
                    "source": source,
                    "record": id_i,
                    "field": ".".join(map(str, first_i["loc"])) or "(modelo)",
                    "error_type": first_i["type"],
                    "message": first_i["msg"],
                    "input": str(first_i["input"])[:60],
                }
            )
    return valid, rejected


def validate_hourly(
    grinding_hourly_raw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida cada lectura horaria del historizador con el contrato `HourlyReading`."""
    records = grinding_hourly_raw.to_dict(orient="records")
    record_ids = grinding_hourly_raw["timestamp"].dt.strftime("%Y-%m-%d %H:%M").tolist()
    valid, rejected = _validate_records(records, HourlyReading, "historizador", record_ids)

    # Registramos el resultado para quien revise la corrida.
    logger.info(
        "Historizador: %d de %d lecturas rechazadas por el contrato.",
        len(rejected),
        len(records),
    )
    hourly_valid = pd.DataFrame(valid).set_index("timestamp")
    return hourly_valid, pd.DataFrame(rejected, columns=REJECTION_COLUMNS)


def validate_lab(
    p80_lab_files: dict[str, Callable[[], pd.DataFrame]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida cada ensayo de la carpeta del laboratorio con el contrato `LabAssay`."""
    valid, rejected = [], []
    for name_i, load_i in sorted(p80_lab_files.items()):
        # Cada archivo se identifica por su nombre, para que el laboratorio sepa cuál revisar.
        records_i = load_i().to_dict(orient="records")
        ids_i = [f"{name_i}.csv"] * len(records_i)
        valid_i, rejected_i = _validate_records(records_i, LabAssay, "laboratorio", ids_i)
        valid.extend(valid_i)
        rejected.extend(rejected_i)

    logger.info(
        "Laboratorio: %d de %d ensayos rechazados por el contrato.",
        len(rejected),
        len(valid) + len(rejected),
    )
    return pd.DataFrame(valid), pd.DataFrame(rejected, columns=REJECTION_COLUMNS)


def combine_rejections(
    hourly_rejections: pd.DataFrame,
    lab_rejections: pd.DataFrame,
) -> pd.DataFrame:
    """Reúne los rechazos de ambas fuentes en un solo reporte."""
    return pd.concat([hourly_rejections, lab_rejections], ignore_index=True)


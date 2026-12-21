"""
Prepara las fuentes de datos del proyecto de ejemplo.

Carga las señales horarias en una base SQLite que emula el historizador y reparte los ensayos
de laboratorio en un archivo CSV por día, como los dejaría el laboratorio en su carpeta.

Uso:
    python scripts/prepare_data.py grinding_hourly.csv p80_lab_daily.csv [fecha de corte]
"""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

HISTORIAN_DB = Path("data/historian/plant.sqlite")
LAB_LANDING = Path("data/landing/lab")


def build_historian(hourly_csv: Path) -> None:
    """Carga las señales horarias en la tabla `grinding_hourly` de la base SQLite."""
    hourly = pd.read_csv(hourly_csv)
    HISTORIAN_DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(HISTORIAN_DB)) as connection:
        hourly.to_sql("grinding_hourly", connection, if_exists="replace", index=False)
        connection.execute("CREATE INDEX idx_timestamp ON grinding_hourly (timestamp)")
        connection.commit()


def split_lab_files(lab_csv: Path, until: str | None = None) -> None:
    """Escribe un archivo CSV por ensayo, con la fecha del ensayo como nombre."""
    lab = pd.read_csv(lab_csv, parse_dates=["sample_time"])
    if until is not None:
        lab = lab[lab["sample_time"] < until]
    LAB_LANDING.mkdir(parents=True, exist_ok=True)
    for day_i, assay_i in lab.groupby(lab["sample_time"].dt.strftime("%Y-%m-%d")):
        assay_i.to_csv(LAB_LANDING / f"{day_i}.csv", index=False)


if __name__ == "__main__":
    # El tercer argumento, opcional, es la fecha desde la que el laboratorio aún no ha
    # entregado sus ensayos.
    arguments = sys.argv[1:]
    build_historian(Path(arguments[0]))
    split_lab_files(Path(arguments[1]), arguments[2] if arguments[2:] else None)

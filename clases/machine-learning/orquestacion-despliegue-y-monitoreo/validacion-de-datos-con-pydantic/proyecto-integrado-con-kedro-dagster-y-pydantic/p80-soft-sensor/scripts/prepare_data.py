"""
Prepara las fuentes de datos del proyecto de ejemplo.

Copia la exportación del historizador en `data/01_raw` y reparte los ensayos de laboratorio
en un archivo CSV por día dentro de `data/01_raw/lab`, como los dejaría el laboratorio.

Uso:
    python scripts/prepare_data.py grinding_hourly.csv p80_lab_daily.csv [fecha de corte]
"""

import shutil
import sys
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/01_raw")
LAB_DIR = RAW_DIR / "lab"


def copy_historian(hourly_csv: Path) -> None:
    """Copia la exportación horaria del historizador."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(hourly_csv, RAW_DIR / "grinding_hourly.csv")


def split_lab_files(lab_csv: Path, until: str | None = None) -> None:
    """Escribe un archivo CSV por ensayo, con la fecha del ensayo como nombre."""
    lab = pd.read_csv(lab_csv, parse_dates=["sample_time"])
    if until is not None:
        lab = lab[lab["sample_time"] < until]
    LAB_DIR.mkdir(parents=True, exist_ok=True)
    for day_i, assay_i in lab.groupby(lab["sample_time"].dt.strftime("%Y-%m-%d")):
        assay_i.to_csv(LAB_DIR / f"{day_i}.csv", index=False)


if __name__ == "__main__":
    # El tercer argumento, opcional, es la fecha desde la que el laboratorio aún no ha
    # entregado sus ensayos.
    arguments = sys.argv[1:]
    copy_historian(Path(arguments[0]))
    split_lab_files(Path(arguments[1]), arguments[2] if arguments[2:] else None)

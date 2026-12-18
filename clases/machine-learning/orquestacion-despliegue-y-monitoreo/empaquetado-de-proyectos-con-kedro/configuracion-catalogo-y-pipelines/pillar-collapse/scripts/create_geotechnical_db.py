"""Crea la base de datos SQLite de pilares a partir del archivo CSV de la clase.

Uso:
    python scripts/create_geotechnical_db.py data/01_raw/pillars_data.csv
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

# Ubicación de la base de datos, la misma que declara la cadena de conexión.
DATABASE_PATH = Path("data/01_raw/geotechnical.db")


def main(csv_path: str) -> None:
    """Lee el CSV de pilares y lo escribe como la tabla "pillars" de la base de datos.

    Parámetros:
        csv_path: Ruta del archivo CSV con un pilar por fila.
    """
    pillars = pd.read_csv(csv_path)

    # Reemplazamos la tabla si ya existe, para que el script se pueda repetir.
    with sqlite3.connect(DATABASE_PATH) as connection:
        pillars.to_sql("pillars", connection, if_exists="replace", index=False)

    print(f"Tabla pillars creada con {len(pillars)} filas en {DATABASE_PATH}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/01_raw/pillars_data.csv")

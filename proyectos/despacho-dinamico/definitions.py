"""Activos y controles del estudio de despacho."""

import os
from pathlib import Path
import subprocess
import sys

import dagster as dg
import numpy as np
import pandas as pd

MODEL = Path(__file__).resolve().parent / "model"
sys.path.insert(0, str(MODEL))

import experiment as study
from sensitivity import replicate


@dg.asset(group_name="preparacion", kinds={"python"})
def model_tests():
    """
    Ejecuta las seis pruebas de calendario, capacidad, ciclos y semillas.
    """
    subprocess.run([sys.executable, str(MODEL / "test_model.py")], check=True)


@dg.asset(group_name="preparacion", kinds={"python"}, deps=[model_tests])
def training():
    """
    Genera los ocho turnos de ajuste del chancador.
    """
    return [study.history(i) for i in range(1, 9)]


@dg.asset(group_name="preparacion", kinds={"python"}, deps=[model_tests])
def evaluation():
    """
    Genera las historias de referencia de los turnos 9 a 40.
    """
    return [study.history(i) for i in range(9, 41)]


@dg.asset(group_name="calibracion", kinds={"pandas"})
def grid(training):
    """
    Compara las 16 combinaciones de tasa de vaciado y capacidad de la tolva.
    """
    return study.calibrate(training)


@dg.asset_check(asset=grid, blocking=True)
def calibration_domain(grid):
    """
    Exige una grilla completa y errores finitos no negativos.
    """
    expected = pd.MultiIndex.from_product([[3450, 3750, 4050, 4350], [420, 600, 760, 990]])
    keys = pd.MultiIndex.from_frame(grid[["rate", "size"]])
    valid = keys.sort_values().equals(expected) and np.isfinite(grid.error).all()
    return dg.AssetCheckResult(passed=bool(valid and grid.error.ge(0).all()))


@dg.asset(group_name="calibracion", kinds={"numpy"})
def parameters(grid):
    """
    Selecciona el mínimo de la grilla de calibración.
    """
    return study.optimum(grid)


@dg.asset(group_name="simulacion", kinds={"scipy"})
def baseline(evaluation, parameters):
    """
    Reconstruye ciclos, tasas por ruta y oportunidades de desvío.
    """
    return study.reference_tables(evaluation, parameters)


@dg.asset(group_name="simulacion", kinds={"pandas"})
def shifts(evaluation, parameters):
    """
    Simula las nueve alternativas de cada turno, incluidas P0 y la réplica.
    """
    return study.compare(evaluation, parameters)


@dg.asset(group_name="simulacion", kinds={"pandas"})
def frontier(evaluation, parameters):
    """
    Estima el compromiso entre espera y recepción de mineral.
    """
    return study.sweep(evaluation, parameters)


@dg.asset(group_name="simulacion", kinds={"pandas"})
def seeds(evaluation, parameters):
    """
    Contrasta P3b y P1 en cinco realizaciones de cada turno.
    """
    return replicate(evaluation, parameters)


def complete_panel(table, column, levels):
    """
    Verifica la presencia de cada pareja una sola vez, sin depender del orden.
    """
    expected = pd.MultiIndex.from_product([range(9, 41), levels])
    observed = pd.MultiIndex.from_frame(table[["shift", column]])
    return observed.sort_values().equals(expected.sort_values())


@dg.asset_check(asset=shifts, blocking=True)
def policy_balance(shifts):
    """
    Exige pares completos y reconcilia el movimiento con las tres palas.
    """
    policies = ["P0", "Réplica", "P1", "P1b", "P2a", "P2b", "P3a", "P3b", "P3c"]
    tons = shifts[["Jade", "Ámbar", "Ónix"]].sum(axis=1, skipna=False)
    valid = complete_panel(shifts, "policy", policies)
    valid = valid and np.isfinite(shifts.movement).all()
    valid = valid and np.allclose(tons, shifts.movement, atol=1e-5, rtol=0)
    return dg.AssetCheckResult(passed=bool(valid), metadata={"rows": len(shifts)})


@dg.asset(group_name="simulacion", kinds={"pandas"})
def paired(shifts):
    """
    Calcula intervalos por remuestreo de turnos completos.
    """
    return study.paired(shifts).reset_index()


@dg.asset(group_name="resultados", kinds={"pandas"})
def tables(grid, baseline, shifts, frontier, seeds, paired):
    """
    Reúne las ocho tablas del estudio antes de escribir los archivos.
    """
    return dict(**baseline, grid=grid, shifts=shifts, frontier=frontier, seeds=seeds, paired=paired)


@dg.asset_check(asset=tables, blocking=True)
def replication_consistency(tables):
    """
    Reconcilia la semilla común con la comparación principal y verifica los barridos.
    """
    repeats = tables["seeds"]
    valid = complete_panel(repeats, "seed", [42, 43, 44, 45, 46])
    valid = valid and complete_panel(tables["frontier"], "weight", [0., .1, .2, .5, 1., 2.])
    valid = valid and complete_panel(tables["latency"], "latency", [0, 60, 120, 240, 360, 600])
    if valid:
        main = tables["shifts"].pivot(index="shift", columns="policy", values="movement")
        repeated = repeats.query("seed == 42").set_index("shift").difference.sort_index()
        valid = np.allclose(repeated, main.P3b - main.P1, atol=1e-5, rtol=0)
    return dg.AssetCheckResult(passed=bool(valid))


@dg.asset(group_name="resultados", kinds={"csv"})
def csv_files(tables):
    """
    Exporta las ocho tablas validadas a la carpeta data.
    """
    study.export(tables)


@dg.asset(group_name="resultados", kinds={"matplotlib"}, deps=[csv_files])
def charts():
    """
    Reconstruye los diez gráficos del estudio en la carpeta assets.
    """
    subprocess.run(
        [sys.executable, str(MODEL / "figures.py")],
        env={**os.environ, "MPLBACKEND": "Agg"},
        check=True,
    )


assets = [
    model_tests, training, evaluation, grid, parameters, baseline, shifts,
    frontier, seeds, paired, tables, csv_files, charts,
]
checks = [calibration_domain, policy_balance, replication_consistency]
job = dg.define_asset_job("relevo", executor_def=dg.in_process_executor)
defs = dg.Definitions(assets=assets, asset_checks=checks, jobs=[job])


if __name__ == "__main__":
    defs.resolve_job_def("relevo").execute_in_process()

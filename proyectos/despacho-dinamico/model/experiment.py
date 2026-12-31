"""Genera los registros de referencia y compara políticas sobre los mismos turnos."""

from pathlib import Path
from itertools import product

import numpy as np
import pandas as pd

from engine import Engine, CrusherParams
from mine import H, make_shift, schedule
from policies import PlanPolicy, GreedyPolicy, ReplayPolicy
from timeline import covered

OUT = Path(__file__).parent.parent / "data"
TRUE = (4050, 760)
METRICS = ["feed", "wait_crusher", "starved"]


def run(data, policy, parameters, seed):
    """
    Ejecuta un turno, controla el balance de la tolva y calcula indicadores.
    """
    drain, capacity = parameters
    engine = Engine(data, policy, CrusherParams("Planta", drain, capacity, 72), seed, 3600)
    result = engine.run()
    loads = result.loads
    running = result.crusher_running_s - result.crusher_starved_s
    processed = running * drain / 3600
    assert abs(capacity / 2 + result.crusher_tons_t - processed - engine.hopper_level) < 1e-5
    assert 0 <= engine.hopper_level <= capacity
    complete = loads.dropna(subset=["t_empty"])
    stats = dict(
        shift=data.shift_id, movement=loads.tons_t.sum(), feed=result.crusher_tons_t,
        processed=processed, starved=result.crusher_starved_s / 3600,
        wait_crusher=loads.queue_dump_s.sum() / 3600,
        wait_loader=loads.queue_loader_s.sum() / 3600,
        cycle=(complete.t_empty - complete.t_assign).mean() / 60,
        cycles=len(complete), loaded=len(loads),
        travel=(complete.empty_s + complete.haul_s).mean() / 60,
    )
    stats.update(loads.groupby("loader").tons_t.sum().to_dict())
    return loads, stats


def history(number):
    """
    Construye una historia ficticia y extrae las tareas de cada camión en orden.
    """
    data = make_shift(number)
    data.hist_plan = schedule(data, 0, fixed=True)
    loads, stats = run(data, PlanPolicy(data, data.hist_plan, 600), TRUE, 17)
    for truck, group in loads.groupby("truck"):
        data.replay[truck] = list(zip(group.loader, group.dump))
    return data, loads, stats


def calibrate(training):
    """
    Minimiza el error relativo de tres medias en los primeros ocho turnos.
    """
    targets = pd.DataFrame([row for _, _, row in training])[METRICS].mean()
    rows = []
    for rate, size in product([3450, 3750, 4050, 4350], [420, 600, 760, 990]):
        replica = [
            run(data, ReplayPolicy(data, 600), (rate, size), 42)[1]
            for data, _, _ in training
        ]
        means = pd.DataFrame(replica)[METRICS].mean()
        error = ((means / targets - 1) ** 2).sum()
        rows.append(dict(rate=rate, size=size, error=error, **means))
    grid = pd.DataFrame(rows)
    return grid


def optimum(grid):
    """
    Selecciona la tasa de vaciado y la capacidad de la tolva con menor error.
    """
    best = grid.loc[grid.error.idxmin()]
    return best.rate, best["size"]


def candidates(data, rate):
    """
    Aísla por etapas las modificaciones del plan y del criterio de asignación.
    """
    yield "Réplica", ReplayPolicy(data, 600)
    yield "P1", PlanPolicy(data, data.hist_plan, 600)
    for name, limit, derate in [("P1b", 5800, False), ("P2a", rate, False), ("P2b", rate, True)]:
        yield name, PlanPolicy(data, schedule(data, limit, derate), 600)
    for name, weight, slack in [("P3a", 0, None), ("P3b", .2, None), ("P3c", .2, .10)]:
        yield name, GreedyPolicy(data, 600, weight, slack, True)


def reactive(data, loads, latency):
    """
    Prueba desvíos hacia recursos ociosos del registro, reservando los intervalos.
    """
    busy = {
        i: list(zip(g.t_load_start, g.t_full))
        for i, g in loads.groupby("loader")
    }
    reservations = {i: [] for i in data.loaders}
    seconds = 0.
    count = 0
    for row in loads.sort_values("t_arrive_loader").itertuples():
        available = []
        for i in data.loaders:
            if i == row.loader:
                continue
            travel = data.travel_transfer[row.loader, i]
            gain = row.queue_loader_s - latency - travel
            if gain <= 0:
                continue
            start = row.t_arrive_loader + latency + travel
            end = start + data.service_median[i]
            if covered(data.loader_ready[i], start, end) < end - start - 1e-6:
                continue
            if any(a < end and b > start for a, b in busy[i] + reservations[i]):
                continue
            available.append((gain, i, start, end))
        if available:
            gain, i, start, end = max(available)
            reservations[i].append((start, end))
            seconds += gain
            count += 1
    return dict(shift=data.shift_id, latency=latency, seconds=seconds, count=count)


def paired(results):
    """
    Remuestrea turnos completos, manteniendo juntos los resultados de cada política.
    """
    rng = np.random.default_rng(42)
    tab = results.pivot(index="shift", columns="policy", values="movement")
    delta = tab.subtract(tab.P1, axis=0)
    draws = rng.integers(0, len(tab), (2000, len(tab)))
    low, high = np.quantile(delta.to_numpy()[draws].mean(axis=1), [.025, .975], axis=0)
    return pd.DataFrame(dict(mean=delta.mean(), low=low, high=high, wins=(delta > 0).mean()))


def reference_tables(evaluation, parameters):
    """
    Recupera el turno 9 y estima las oportunidades de desvío en los 32 turnos.
    """
    data, cycles, _ = evaluation[0]
    plan = schedule(data, parameters[0], True)
    rates = pd.DataFrame([
        {"start": t, **{f"{i}/{j}": v for (i, j), v in block.items()}}
        for t, block in zip(plan.starts, plan.rates)
    ]).fillna(0)
    delays = [
        reactive(case, loads, delay)
        for case, loads, _ in evaluation
        for delay in [0, 60, 120, 240, 360, 600]
    ]
    return dict(cycles=cycles, plan=rates, latency=pd.DataFrame(delays))


def compare(evaluation, parameters):
    """
    Conserva la referencia, la réplica y las siete políticas de cada turno.
    """
    rows = []
    for data, _, stats in evaluation:
        rows.append(dict(policy="P0", **stats))
        for name, policy in candidates(data, parameters[0]):
            _, row = run(data, policy, parameters, 42)
            rows.append(dict(policy=name, **row))
    return pd.DataFrame(rows)


def sweep(evaluation, parameters):
    """
    Repite cada turno con seis penalizaciones de la espera en planta.
    """
    rows = []
    for data, _, _ in evaluation:
        for weight in [0., .1, .2, .5, 1., 2.]:
            policy = GreedyPolicy(data, 600, weight, None, True)
            _, row = run(data, policy, parameters, 42)
            rows.append(dict(weight=weight, **row))
    return pd.DataFrame(rows)


def export(tables):
    """
    Escribe las tablas del estudio con los nombres que utiliza el blog.
    """
    OUT.mkdir(exist_ok=True)
    for name, table in tables.items():
        table.to_csv(OUT / f"{name}.csv", index=False)


def main():
    """
    Ejecuta la comparación sin el orquestador.
    """
    grid = calibrate([history(i) for i in range(1, 9)])
    parameters = optimum(grid)
    print("Parámetros", parameters, flush=True)
    evaluation = [history(i) for i in range(9, 41)]
    results = compare(evaluation, parameters)
    export(dict(
        **reference_tables(evaluation, parameters),
        grid=grid,
        shifts=results,
        paired=paired(results).reset_index(),
        frontier=sweep(evaluation, parameters),
    ))
    print(results.groupby("policy").mean().round(2).to_string())


if __name__ == "__main__":
    main()

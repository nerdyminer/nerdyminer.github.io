"""Construcción de una mina enteramente sintética. Unidades base: segundos, metros y toneladas."""

import numpy as np

from inputs import ShiftInputs
from lp_model import SlotInputs, solve_slot
from plan import PlanSchedule
from roads import DUMPS, LOADERS, travel_seconds
from timeline import covered

H = 43200
RATES = {"Ámbar": 3250, "Jade": 3550, "Ónix": 3900}
MIX = {
    "Ámbar": [("Planta", .8), ("Acopio", .2)],
    "Jade": [("Planta", .65), ("Acopio", .35)],
    "Ónix": [("Botadero", 1.)],
}
# Calculamos las medianas de conducción sobre la red vial del rajo.
EMPTY = {j: [travel_seconds(j, i, loaded=False) for i in LOADERS] for j in DUMPS}
FULL = {i: [travel_seconds(i, j, loaded=True) for j, _ in MIX[i]] for i in LOADERS}
TRANSFER = {
    (i, k): travel_seconds(i, k, loaded=False) for i in LOADERS for k in LOADERS if i != k
}
LOAD = {"Ámbar": 174, "Jade": 195, "Ónix": 152}
SLOTS = list(range(0, H, 900))


def windows(start, duration, first=0):
    """
    Construye dos intervalos de disponibilidad separados por una detención.
    """
    return np.array([[first, start], [start + duration, H]], dtype=float)


def make_shift(number):
    """
    Genera los caminos, los registros de servicio y las ventanas de un turno.

    Parámetros:
    -----------
    number : Número entero que identifica la realización sintética del turno.

    Retorna:
    --------
    data : Instancia que reúne los calendarios, la flota y las rutas admisibles.
    """
    rng = np.random.default_rng(42000 + number)
    trucks = [f"Volquete {i:02}" for i in range(1, 21)]
    weather = rng.uniform(.91, 1.12)
    samples = {}
    for name in LOADERS:
        tonnes = rng.uniform(169, 201, 100)
        load = LOAD[name] * (tonnes / 185) * rng.lognormal(0, .13, 100)
        samples[name] = np.column_stack((rng.uniform(26, 58, 100), load, tonnes))
    data = ShiftInputs(
        shift_id=number,
        horizon_s=H,
        crusher="Planta",
        trucks=trucks,
        truck_ready={
            k: windows(rng.integers(14000, 30000), rng.integers(950, 2200), i * 42)
            for i, k in enumerate(trucks)
        },
        truck_start={k: list(DUMPS)[i % 3] for i, k in enumerate(trucks)},
        loaders=list(LOADERS),
        loader_ready={
            i: windows(rng.integers(7500, 35000), rng.integers(900, 2900))
            for i in LOADERS
        },
        loader_rows=samples,
        dump_time={j: rng.uniform(55, 101, 80) for j in DUMPS},
        dump_type={j: j for j in DUMPS},
        travel_loaded={
            (i, j): FULL[i][k] * weather for i in MIX for k, (j, _) in enumerate(MIX[i])
        },
        travel_empty={
            (j, i): EMPTY[j][k] * weather for j in DUMPS for k, i in enumerate(LOADERS)
        },
        travel_transfer={pair: seconds * weather for pair, seconds in TRANSFER.items()},
        travel_sigma=.13,
        loader_xyz=LOADERS,
        dump_xyz=DUMPS,
        crusher_running=windows(rng.integers(6000, 31000), rng.integers(600, 3000)),
        replay={k: [] for k in trucks},
        hist_plan=PlanSchedule.from_solutions([0.], [{}]),
        slots=[],
        dest_mix={(i, h): row for i, row in MIX.items() for h in range(-1, 12)},
        work_rate_prior={i: 3600 * 185 / LOAD[i] for i in LOADERS},
        service_median={i: float(np.median(a[:, 0] + a[:, 1])) for i, a in samples.items()},
        dump_median={j: 78 for j in DUMPS},
    )
    return data


def schedule(data, capacity, derate=False, fixed=False):
    """
    Integra las tasas de cada solución durante sus quince minutos de vigencia.
    """
    solutions = []
    for t in SLOTS:
        ready = lambda w: covered(w, t, t + 900) / 900
        shovels = {
            i: ready(w) * (min(RATES[i], .85 * data.work_rate_prior[i]) if derate else RATES[i])
            for i, w in data.loader_ready.items()
        }
        if fixed:
            # Referencia del plan nominal, sin resolver la red.
            rates = {(i, j): shovels[i] * fraction for i in MIX for j, fraction in MIX[i]}
        else:
            slot = SlotInputs(
                t, shovels, {"Planta": capacity, "Acopio": 1400},
                list(data.travel_loaded), sum(map(ready, data.truck_ready.values())), 185,
            )
            rates = solve_slot(
                slot, lambda i, j: data.travel_loaded[i, j],
                lambda j, i: data.travel_empty[j, i],
                data.service_median, data.dump_median, 1e9,
            )
        solutions.append(rates)
    return PlanSchedule.from_solutions(SLOTS, solutions)

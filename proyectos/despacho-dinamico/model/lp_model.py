"""FMS-like linear program of path rates, solved per 15-minute slot.

Purpose: reproduce the first stage of FMS (a production LP over loaded and empty paths) so the
same machinery can be re-solved with corrected inputs. The model maximises loaded tonnes per hour
subject to loader dig rates, dump capacities, the truck-hours of the available fleet and flow
balance (every loaded truck that reaches a dump leaves it empty towards some loader).

Formulation (rates in t/h, times in s, payload ``P`` in t per truck):

    max   sum_ik x_ik  -  eps * truck_seconds
    s.t.  sum_k x_ik <= S_i                                   (loader dig rate)
          sum_i x_ik <= C_k                                   (dump capacity, finite only)
          sum_k x_ik  = sum_k y_ki                            (loader balance)
          sum_i x_ik  = sum_i y_ki                            (dump balance)
          sum_ik x_ik (tL_ik + s_i + d_k) / P + sum_ki y_ki tE_ki / P <= 3600 N   (fleet)
          x, y >= 0

``eps`` only breaks ties in favour of fewer truck-seconds; it approximates a lexicographic objective.

Limitations: no queueing (rates up to a capacity cost nothing extra), no priorities, blending or
equal-feed constraints, and empty paths are allowed between every dump and loader of the slot.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

Pair = tuple[str, str]
TIE_BREAK = 1.0e-7


@dataclass
class SlotInputs:
    """
    Inputs of one LP slot (one FMS solve in force at the slot start).
    """

    t_from: float
    shovels: dict[str, float]
    dumps: dict[str, float]
    pairs: list[Pair]
    fleet: float
    payload_t: float


def solve_slot(
    slot: SlotInputs,
    loaded_s: Callable[[str, str], float],
    empty_s: Callable[[str, str], float],
    service_s: dict[str, float],
    dump_s: dict[str, float],
    unlimited_tph: float,
) -> dict[Pair, float]:
    """
    Calcula las tasas cargadas de un bloque mediante programación lineal.

    Parámetros:
    -----------
    slot : Registro que reúne las capacidades, las rutas, la carga útil y la flota disponible.
    loaded_s : Función que entrega el tiempo de viaje cargado en segundos entre pala y destino.
    empty_s : Función que entrega la duración del retorno vacío en segundos.
    service_s : Diccionario de segundos de maniobra y carguío por pala.
    dump_s : Diccionario de segundos de volteo por destino.
    unlimited_tph : Umbral en toneladas por hora a partir del cual se omite la cota de recepción.

    Retorna:
    --------
    rates : Diccionario que asocia cada ruta activa con su tasa en toneladas por hora.
        Si no hay rutas o camiones disponibles, el diccionario queda vacío.
    """
    pairs = [pair_i for pair_i in slot.pairs if pair_i[0] in slot.shovels]
    if not pairs or slot.fleet <= 0:
        return {}
    loaders = sorted({pair_i[0] for pair_i in pairs})
    dumps = sorted({pair_i[1] for pair_i in pairs})
    empties = [(dump_j, loader_i) for dump_j in dumps for loader_i in loaders]
    n_x = len(pairs)
    n_y = len(empties)

    # Truck-seconds per tonne on each loaded and empty path, for the fleet row and the tie-break.
    cost_x = np.array(
        [
            (loaded_s(loader_i, dump_k) + service_s.get(loader_i, 0.0) + dump_s.get(dump_k, 0.0))
            / slot.payload_t
            for loader_i, dump_k in pairs
        ]
    )
    cost_y = np.array([empty_s(dump_j, loader_i) / slot.payload_t for dump_j, loader_i in empties])
    objective = np.concatenate([-np.ones(n_x) + TIE_BREAK * cost_x, TIE_BREAK * cost_y])

    # Inequalities: loader dig rates, finite dump capacities and the fleet's truck-seconds per hour.
    rows_ub = []
    bounds_ub = []
    for loader_i in loaders:
        rows_ub.append(
            np.concatenate(
                [[1.0 if pair_k[0] == loader_i else 0.0 for pair_k in pairs], np.zeros(n_y)]
            )
        )
        bounds_ub.append(slot.shovels[loader_i])
    for dump_j in dumps:
        capacity_j = slot.dumps.get(dump_j, unlimited_tph)
        if capacity_j < unlimited_tph:
            rows_ub.append(
                np.concatenate(
                    [[1.0 if pair_k[1] == dump_j else 0.0 for pair_k in pairs], np.zeros(n_y)]
                )
            )
            bounds_ub.append(capacity_j)
    rows_ub.append(np.concatenate([cost_x, cost_y]))
    bounds_ub.append(3600.0 * slot.fleet)

    # Equalities: flow balance at every loader and every dump.
    rows_eq = []
    for loader_i in loaders:
        rows_eq.append(
            np.concatenate(
                [
                    [1.0 if pair_k[0] == loader_i else 0.0 for pair_k in pairs],
                    [-1.0 if empty_k[1] == loader_i else 0.0 for empty_k in empties],
                ]
            )
        )
    for dump_j in dumps:
        rows_eq.append(
            np.concatenate(
                [
                    [1.0 if pair_k[1] == dump_j else 0.0 for pair_k in pairs],
                    [-1.0 if empty_k[0] == dump_j else 0.0 for empty_k in empties],
                ]
            )
        )
    result = linprog(
        objective,
        A_ub=np.array(rows_ub),
        b_ub=np.array(bounds_ub),
        A_eq=np.array(rows_eq),
        b_eq=np.zeros(len(rows_eq)),
        bounds=(0, None),
        method="highs",
    )
    if not result.success:
        raise RuntimeError(result.message)
    return {
        pair_i: float(rate_i)
        for pair_i, rate_i in zip(pairs, result.x[:n_x], strict=True)
        if rate_i > 1e-6
    }

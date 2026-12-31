"""Contrato de un turno sintético."""

from dataclasses import dataclass, field

import numpy as np



from lp_model import SlotInputs
from plan import PlanSchedule


Pair = tuple[str, str]


@dataclass
class ShiftInputs:
    """
    Everything one shift's simulation needs; see the module docstring for the sources.
    """

    shift_id: int
    horizon_s: float
    crusher: str
    trucks: list[str]
    truck_ready: dict[str, np.ndarray]
    truck_start: dict[str, str]
    loaders: list[str]
    loader_ready: dict[str, np.ndarray]
    loader_rows: dict[str, np.ndarray]
    dump_time: dict[str, np.ndarray]
    dump_type: dict[str, str]
    travel_loaded: dict[Pair, float]
    travel_empty: dict[Pair, float]
    travel_transfer: dict[Pair, float]
    travel_sigma: float
    loader_xyz: dict[str, tuple[float, float, float]]
    dump_xyz: dict[str, tuple[float, float, float]]
    crusher_running: np.ndarray
    replay: dict[str, list[Pair]]
    hist_plan: PlanSchedule
    slots: list[SlotInputs]
    dest_mix: dict[tuple[str, int], list[tuple[str, float]]]
    work_rate_prior: dict[str, float]
    truck_first: dict[str, tuple[str, float]] = field(default_factory=dict)
    crusher_tip_cap_s: float = float("inf")
    service_median: dict[str, float] = field(default_factory=dict)
    dump_median: dict[str, float] = field(default_factory=dict)

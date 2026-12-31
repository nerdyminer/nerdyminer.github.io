"""Piecewise-constant plans of path rates and their cumulative targets.

Purpose: a plan is a sequence of LP solutions; solution ``j`` holds from ``starts[j]`` until the
next start, and gives a loaded rate ``r_ik`` (t/h) for each path from loader ``i`` to dump ``k``.
The plan-following policy compares, for every loader and path, the tonnes the plan asks for up to
an instant (the cumulative target) with the tonnes already committed to it. Cumulative targets are
precomputed at the solution boundaries so each query is a binary search plus one product.

Example:
    >>> plan = PlanSchedule.from_solutions([0.0], [{("Ámbar", "Planta"): 3600.0}])
    >>> plan.target_pair(("Ámbar", "Planta"), 1800.0)
    1800.0
"""

from dataclasses import dataclass, field

import numpy as np

Pair = tuple[str, str]


@dataclass
class PlanSchedule:
    """
    Path rates per solution, with cumulative targets per path and per loader.
    """

    starts: np.ndarray
    rates: list[dict[Pair, float]]
    _pair_cum: dict[Pair, np.ndarray] = field(default_factory=dict, repr=False)
    _loader_cum: dict[str, np.ndarray] = field(default_factory=dict, repr=False)

    @classmethod
    def from_solutions(
        cls,
        starts: list[float],
        rates: list[dict[Pair, float]],
    ) -> "PlanSchedule":
        """
        Build a schedule from solution start times (ascending) and their path rates.
        """
        order = np.argsort(starts)
        plan = cls(
            starts=np.asarray(starts, dtype=float)[order],
            rates=[rates[k] for k in order],
        )
        plan._precompute()
        return plan

    @classmethod
    def empty(cls) -> "PlanSchedule":
        """
        A schedule without solutions (every rate is zero).
        """
        return cls.from_solutions([], [])

    def _precompute(self) -> None:
        """
        Cumulative tonnes at each solution start, per path and per loader.
        """
        pairs = sorted({pair_i for rates_i in self.rates for pair_i in rates_i})
        loaders = sorted({pair_i[0] for pair_i in pairs})
        durations_h = np.diff(self.starts) / 3600.0
        for pair_i in pairs:
            rate_i = np.array([rates_j.get(pair_i, 0.0) for rates_j in self.rates])
            self._pair_cum[pair_i] = np.concatenate([[0.0], np.cumsum(rate_i[:-1] * durations_h)])
        for loader_i in loaders:
            rate_i = np.array(
                [
                    sum(value_k for pair_k, value_k in rates_j.items() if pair_k[0] == loader_i)
                    for rates_j in self.rates
                ]
            )
            self._loader_cum[loader_i] = np.concatenate(
                [[0.0], np.cumsum(rate_i[:-1] * durations_h)]
            )

    def _index(self, t: float) -> int:
        """
        Index of the solution in force at ``t`` (``-1`` before the first).
        """
        return int(np.searchsorted(self.starts, t, side="right")) - 1

    def rates_at(self, t: float) -> dict[Pair, float]:
        """
        Path rates in force at ``t`` (empty before the first solution).
        """
        j = self._index(t)
        return self.rates[j] if j >= 0 else {}

    def target_pair(self, pair: Pair, t: float) -> float:
        """
        Tonnes the plan asks of path ``pair`` from the first solution up to ``t``.
        """
        return self._target(self._pair_cum.get(pair), pair, t, by_loader=False)

    def target_loader(self, loader: str, t: float) -> float:
        """
        Tonnes the plan asks of all paths from ``loader`` up to ``t``.
        """
        return self._target(self._loader_cum.get(loader), loader, t, by_loader=True)

    def _target(self, cum: np.ndarray | None, key, t: float, by_loader: bool) -> float:
        """
        Cumulative target at ``t`` from the precomputed boundary values.
        """
        j = self._index(t)
        if cum is None or j < 0:
            return 0.0
        rates_j = self.rates[j]
        if by_loader:
            rate_j = sum(value_k for pair_k, value_k in rates_j.items() if pair_k[0] == key)
        else:
            rate_j = rates_j.get(key, 0.0)
        return float(cum[j] + rate_j * (t - self.starts[j]) / 3600.0)

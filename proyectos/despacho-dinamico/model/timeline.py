"""Interval arithmetic on sorted, non-overlapping ``[start, end)`` windows in shift seconds.

Purpose: equipment readiness (Listo intervals) and crusher running time (plant not down) are both
sets of windows. The engine needs three questions answered fast: when is the next ready instant,
how much running time lies between two instants, and when will a given amount of running time have
elapsed. Windows are ``numpy`` arrays of shape ``(k, 2)``.
"""

import numpy as np


def merge_windows(windows: np.ndarray) -> np.ndarray:
    """
    Sort windows and merge overlapping or touching ones; empty windows are dropped.
    """
    if len(windows) == 0:
        return np.zeros((0, 2))
    ordered = windows[np.argsort(windows[:, 0])]
    ordered = ordered[ordered[:, 1] > ordered[:, 0]]
    merged: list[list[float]] = []
    for start_i, end_i in ordered:
        if merged and start_i <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end_i)
        else:
            merged.append([start_i, end_i])
    return np.array(merged, dtype=float).reshape(-1, 2)


def next_ready(windows: np.ndarray, t: float) -> float | None:
    """
    Earliest instant ``>= t`` inside a window, or ``None`` when no window remains.
    """
    if len(windows) == 0:
        return None
    k = int(np.searchsorted(windows[:, 1], t, side="right"))
    if k >= len(windows):
        return None
    return max(t, float(windows[k, 0]))


def is_ready(windows: np.ndarray, t: float) -> bool:
    """
    Whether ``t`` falls inside a window.
    """
    ready = next_ready(windows, t)
    return ready is not None and ready == t


def covered(windows: np.ndarray, t0: float, t1: float) -> float:
    """
    Length of the windows' overlap with ``[t0, t1]`` (seconds).
    """
    if t1 <= t0 or len(windows) == 0:
        return 0.0
    overlap = np.clip(np.minimum(windows[:, 1], t1) - np.maximum(windows[:, 0], t0), 0, None)
    return float(overlap.sum())


def advance(windows: np.ndarray, t0: float, amount: float) -> float:
    """
    Instant at which ``amount`` seconds of window time have elapsed after ``t0``.

    Returns ``inf`` when the windows end before that amount is reached.
    """
    if amount <= 0:
        return t0
    remaining = amount
    for start_i, end_i in windows:
        if end_i <= t0:
            continue
        start_i = max(start_i, t0)
        length_i = end_i - start_i
        if length_i >= remaining:
            return float(start_i + remaining)
        remaining -= length_i
    return float("inf")

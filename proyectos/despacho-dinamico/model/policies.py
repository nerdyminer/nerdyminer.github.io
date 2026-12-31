"""Allocation policies: historical replay and plan following (FMS-like second stage).

Purpose: the engine asks a policy two questions, which loader an empty truck goes to and which dump
a loaded truck goes to. Policies differ only in those answers.

``ReplayPolicy`` repeats each truck's historical sequence of (loader, dump) decisions. It isolates
the physics of the simulator: with history's decisions, the simulated queues, idle time and
tonnes must match history (validation of the model, not of a policy). Simulated times drift from
history, so a truck can reach a loader that, at that moment, is stopped; a task whose loader will
not be ready within ``ready_lookahead_s`` of arrival is deferred and the truck takes its next task
with a ready loader, as a dispatcher would. No task is dropped by the deferral.

``PlanPolicy`` follows a plan of path rates the way FMS's second stage does: the loader whose
cumulative planned tonnes, at the truck's arrival time, exceed most the tonnes already committed to
it gets the truck; after loading, the path from that loader with the largest deficit gets the dump.
Deficits are capped at ``cap_h`` hours of plan so a loader returning from a stoppage does not
absorb the whole fleet. When the plan has no path for a loader, the historical destination mix of
that loader and hour decides.

``GreedyPolicy`` uses no plan: an empty truck goes to the loader where its loading would start
earliest (travel, then the loader's expected backlog of trucks already sent and not yet loaded),
among loaders ready within ``ready_lookahead_s`` of arrival. The destination keeps the loader's
historical hourly mix, so each shovel's material keeps its admissible destinations. It is the
simplest dynamic rule (P3a): it reacts to queues, which the plan-following rule ignores. With a
positive ``crusher_weight`` (P3b) the score adds, weighted, for the loader's share of
crusher-bound loads, the wait the
truck would expect at the crusher: the tonnes already committed to it (hopper, queue, loaded trucks
on their way and the crusher share of empty trucks sent to loaders) drained at the calibrated rate,
minus the time the truck needs to get there. With ``mix_slack`` (P3c) a loader is eligible only
while its committed tonnes stay below its historical tonnes of the shift, paced over the shift,
times ``1 + mix_slack``, and loaders behind their historical pace have priority: the same faces are
mined in the same proportion as history, so the gain is
pure timing, not a change of the mining mix (the short-term plan, G4, is not available).

With ``active_hours_only`` a loader is eligible only in the hours of the shift in which it loaded
at least one truck in history. FMS reports auxiliary loaders (backfill, stockpile rehandle) as
ready for most of the shift even when they have no production face; without this rule a plan-free
policy would read them as spare digging capacity.
"""

from typing import Protocol

import numpy as np

from engine import STOP
from inputs import ShiftInputs
from plan import PlanSchedule
from timeline import next_ready


class Policy(Protocol):
    """
    What the engine needs from a policy.
    """

    def bind(self, engine) -> None: ...  # noqa: ANN001, D102

    def choose_loader(self, truck: str, t: float, origin: str) -> str | None: ...  # noqa: D102

    def choose_dump(self, truck: str, t: float, loader: str, tons_t: float) -> str: ...  # noqa: D102

    def on_cycle_end(self, truck: str, t: float) -> None: ...  # noqa: D102

    def on_warm_start(self, truck: str, loader: str) -> None: ...  # noqa: D102


class DestinationMix:
    """
    Destination that keeps a loader's historical mix within each hour of the shift.

    Counts are kept per ``(loader, hour)``, so each hour reproduces that hour's shares (the crusher
    share drops when the crusher was down, for example). Hours without history use the loader's
    shift-level mix.
    """

    def __init__(self, inputs: ShiftInputs) -> None:
        self.inputs = inputs
        self.count: dict[tuple[str, int, str], int] = {}

    def choose(self, loader: str, t: float) -> str:
        """
        Destination with the largest share deficit in the current hour.
        """
        hour = int(t // 3600)
        mix = self.inputs.dest_mix.get((loader, hour))
        if not mix:
            hour = -1
            mix = self.inputs.dest_mix.get((loader, -1))
        if not mix:
            return self.inputs.crusher
        sent = sum(self.count.get((loader, hour, dump_k), 0) for dump_k, _ in mix)
        choice = max(
            mix,
            key=lambda item: item[1] * (sent + 1) - self.count.get((loader, hour, item[0]), 0),
        )[0]
        self.count[(loader, hour, choice)] = self.count.get((loader, hour, choice), 0) + 1
        return choice


class ReplayPolicy:
    """
    Each truck repeats its historical sequence of (loader, dump) decisions.
    """

    def __init__(self, inputs: ShiftInputs, ready_lookahead_s: float = float("inf")) -> None:
        self.inputs = inputs
        self.ready_lookahead_s = ready_lookahead_s
        self.engine = None
        self.sequence = {truck_i: list(tasks_i) for truck_i, tasks_i in inputs.replay.items()}
        self.position = {truck_i: 0 for truck_i in self.sequence}
        self.pending: dict[str, str] = {}
        self.loaders = set(inputs.loaders)
        self.fallback = {
            loader_i: mix_i[0][0]
            for (loader_i, hour_i), mix_i in inputs.dest_mix.items()
            if hour_i == -1
        }

    def bind(self, engine) -> None:  # noqa: ANN001
        """
        Keep the engine for travel estimates.
        """
        self.engine = engine

    def _ready_on_arrival(self, loader: str, t: float, origin: str) -> bool:
        """
        Whether ``loader`` is ready within the lookahead of the truck's arrival.
        """
        arrival = t + self.engine.base_travel(origin, loader, loaded=False)
        ready = next_ready(self.inputs.loader_ready[loader], arrival)
        return ready is not None and ready - arrival <= self.ready_lookahead_s

    def choose_loader(self, truck: str, t: float, origin: str) -> str | None:
        """
        Next historical task with a simulable loader, deferring tasks whose loader is down.
        """
        tasks = self.sequence.get(truck, [])
        start = self.position.get(truck, 0)
        candidates = [k for k in range(start, len(tasks)) if tasks[k][0] in self.loaders]
        if not candidates:
            self.position[truck] = len(tasks)
            return STOP
        chosen = next(
            (k for k in candidates if self._ready_on_arrival(tasks[k][0], t, origin)),
            candidates[0],
        )
        # Move the chosen task to the current position; skipped tasks keep their order.
        task = tasks.pop(chosen)
        tasks.insert(start, task)
        self.position[truck] = start + 1
        self.pending[truck] = task[1]
        return task[0]

    def on_warm_start(self, truck: str, loader: str) -> None:
        """
        Consume the historical first task (the warm-start load) and keep its dump.
        """
        tasks = self.sequence.get(truck, [])
        if tasks and tasks[0][0] == loader:
            self.position[truck] = 1
            self.pending[truck] = tasks[0][1]

    def choose_dump(self, truck: str, t: float, loader: str, tons_t: float) -> str:
        """
        The historical dump of the task (the loader's first mix entry if none is pending).
        """
        if truck not in self.pending:
            return self.fallback.get(loader, "")
        return self.pending.pop(truck)

    def on_cycle_end(self, truck: str, t: float) -> None:
        """
        Nothing to update.
        """


class PlanPolicy:
    """
    Send trucks to the loader and path most behind a plan of path rates.
    """

    def __init__(
        self,
        inputs: ShiftInputs,
        plan: PlanSchedule,
        ready_lookahead_s: float,
        cap_h: float = 0.5,
    ) -> None:
        self.inputs = inputs
        self.plan = plan
        self.ready_lookahead_s = ready_lookahead_s
        self.cap_h = cap_h
        self.loaders = list(inputs.loaders)
        tons = np.concatenate(
            [rows_i[:, 2] for rows_i in inputs.loader_rows.values() if len(rows_i)]
        )
        self.payload_t = float(np.median(tons)) if len(tons) else 185.0
        self.committed_loader: dict[str, float] = {}
        self.committed_pair: dict[tuple[str, str], float] = {}
        self.mix = DestinationMix(inputs)
        self.engine = None

    def bind(self, engine) -> None:  # noqa: ANN001
        """
        Keep the engine for travel estimates.
        """
        self.engine = engine

    def _deficit(self, target_t: float, committed_t: float, rate_tph: float) -> float:
        """
        Planned minus committed tonnes, capped at ``cap_h`` hours of the current rate.
        """
        return min(target_t - committed_t, rate_tph * self.cap_h)

    def choose_loader(self, truck: str, t: float, origin: str) -> str | None:
        """
        Ready loader with the largest capped deficit at the truck's arrival; else the nearest.
        """
        rates = self.plan.rates_at(t)
        loader_rate: dict[str, float] = {}
        for (loader_k, _), rate_k in rates.items():
            loader_rate[loader_k] = loader_rate.get(loader_k, 0.0) + rate_k
        best = None
        best_score = -np.inf
        nearest = None
        nearest_s = np.inf
        for loader_i in self.loaders:
            arrival_i = t + self.engine.base_travel(origin, loader_i, loaded=False)
            ready_i = next_ready(self.inputs.loader_ready[loader_i], arrival_i)
            if ready_i is None or ready_i - arrival_i > self.ready_lookahead_s:
                continue
            if arrival_i - t < nearest_s:
                nearest = loader_i
                nearest_s = arrival_i - t
            rate_i = loader_rate.get(loader_i, 0.0)
            if rate_i <= 0:
                continue
            score_i = self._deficit(
                self.plan.target_loader(loader_i, arrival_i),
                self.committed_loader.get(loader_i, 0.0),
                rate_i,
            )
            if score_i > best_score:
                best = loader_i
                best_score = score_i
        choice = best or nearest
        if choice is not None:
            self.committed_loader[choice] = self.committed_loader.get(choice, 0.0) + self.payload_t
        return choice

    def choose_dump(self, truck: str, t: float, loader: str, tons_t: float) -> str:
        """
        Path from the loader with the largest capped deficit; else the historical mix.
        """
        rates = {
            pair_k: rate_k
            for pair_k, rate_k in self.plan.rates_at(t).items()
            if pair_k[0] == loader
        }
        best = None
        best_score = -np.inf
        for pair_i, rate_i in rates.items():
            arrival_i = t + self.engine.base_travel(loader, pair_i[1], loaded=True)
            score_i = self._deficit(
                self.plan.target_pair(pair_i, arrival_i),
                self.committed_pair.get(pair_i, 0.0),
                rate_i,
            )
            if score_i > best_score:
                best = pair_i[1]
                best_score = score_i
        if best is None:
            best = self.mix.choose(loader, t)
        self.committed_pair[(loader, best)] = self.committed_pair.get((loader, best), 0.0) + tons_t
        return best

    def on_warm_start(self, truck: str, loader: str) -> None:
        """
        Count the warm-start load as committed to its loader.
        """
        self.committed_loader[loader] = self.committed_loader.get(loader, 0.0) + self.payload_t

    def on_cycle_end(self, truck: str, t: float) -> None:
        """
        Nothing to update.
        """


class GreedyPolicy:
    """
    Send each empty truck to the loader where its loading would start earliest (P3a).
    """

    def __init__(
        self,
        inputs: ShiftInputs,
        ready_lookahead_s: float,
        crusher_weight: float = 0.0,
        mix_slack: float | None = None,
        active_hours_only: bool = False,
    ) -> None:
        self.inputs = inputs
        self.mix_slack = mix_slack
        self.active_hours_only = active_hours_only
        self.committed_t: dict[str, float] = {}
        tasks = [task_k for tasks_k in inputs.replay.values() for task_k in tasks_k]
        self.history_t = {
            loader_i: sum(1 for task_k in tasks if task_k[0] == loader_i) * self._payload(loader_i)
            for loader_i in inputs.loaders
        }
        self.ready_lookahead_s = ready_lookahead_s
        self.crusher_weight = crusher_weight
        self.crusher_aware = crusher_weight > 0
        self.mix = DestinationMix(inputs)
        self.engine = None

    def bind(self, engine) -> None:  # noqa: ANN001
        """
        Keep the engine for travel estimates and loader backlogs.
        """
        self.engine = engine

    def _backlog(self, loader: str) -> int:
        """
        Trucks sent to ``loader`` that have not started loading (en route or queued).
        """
        return sum(
            1
            for record_i in self.engine.current.values()
            if record_i.loader == loader and not np.isfinite(record_i.t_load_start)
        )

    def _crusher_share(self, loader: str, t: float) -> float:
        """
        Share of the loader's historical loads of this hour that went to the crusher.
        """
        mix = self.inputs.dest_mix.get((loader, int(t // 3600))) or self.inputs.dest_mix.get(
            (loader, -1),
            [],
        )
        return sum(share_k for dump_k, share_k in mix if dump_k == self.inputs.crusher)

    def _crusher_backlog_t(self, t: float) -> float:
        """
        Tonnes committed to the crusher: hopper, queue, loaded trucks and empty-truck shares.
        """
        engine = self.engine
        engine._drain_hopper(t)
        backlog = engine.hopper_level
        for record_i in engine.current.values():
            if record_i.dump is not None:
                if record_i.dump == self.inputs.crusher and not np.isfinite(record_i.t_dump_start):
                    backlog += record_i.tons_t
            else:
                backlog += self._crusher_share(record_i.loader, t) * self._payload(record_i.loader)
        return backlog

    def _payload(self, loader: str) -> float:
        """
        Median payload of a loader's samples.
        """
        rows = self.inputs.loader_rows.get(loader)
        return float(np.median(rows[:, 2])) if rows is not None and len(rows) else 185.0

    def choose_loader(self, truck: str, t: float, origin: str) -> str | None:
        """
        Ready loader minimising the expected start of loading (plus crusher wait, P3b).
        """
        best = None
        best_start = np.inf
        best_behind = False
        backlog_t = self._crusher_backlog_t(t) if self.crusher_aware else 0.0
        drain_tph = self.engine.crusher.drain_tph
        for loader_i in self.inputs.loaders:
            arrival_i = t + self.engine.base_travel(origin, loader_i, loaded=False)
            ready_i = next_ready(self.inputs.loader_ready[loader_i], arrival_i)
            if ready_i is None or ready_i - arrival_i > self.ready_lookahead_s:
                continue
            if self.active_hours_only and not self._active(loader_i, arrival_i):
                continue
            if self.mix_slack is not None and not self._within_mix(loader_i, arrival_i):
                continue
            service_i = self.inputs.service_median.get(loader_i, 180.0)
            free_i = max(self.engine.loader_free_at[loader_i], t)
            start_i = max(ready_i, free_i + self._backlog(loader_i) * service_i)
            if self.crusher_aware:
                share_i = self._crusher_share(loader_i, t)
                if share_i > 0:
                    to_crusher_i = (
                        start_i
                        + service_i
                        + self.engine.base_travel(
                            loader_i,
                            self.inputs.crusher,
                            loaded=True,
                        )
                    )
                    clear_i = t + 3600.0 * backlog_t / drain_tph
                    start_i += self.crusher_weight * share_i * max(clear_i - to_crusher_i, 0.0)
            # Under the mix rule a loader behind its historical pace beats any loader ahead of it.
            behind_i = self.mix_slack is not None and self._behind_pace(loader_i, arrival_i)
            if (behind_i and not best_behind) or (behind_i == best_behind and start_i < best_start):
                best = loader_i
                best_start = start_i
                best_behind = behind_i
        if best is not None:
            self.committed_t[best] = self.committed_t.get(best, 0.0) + self._payload(best)
        return best

    def _active(self, loader: str, arrival: float) -> bool:
        """
        Whether the loader loaded at least one truck in this hour of the shift in history.
        """
        last_hour = int(self.inputs.horizon_s // 3600) - 1
        hour = min(max(int(arrival // 3600), 0), last_hour)
        return (loader, hour) in self.inputs.dest_mix

    def _behind_pace(self, loader: str, arrival: float) -> bool:
        """
        Whether the loader's committed tonnes are below its paced historical tonnes.
        """
        pace = min(1.0, arrival / self.inputs.horizon_s)
        return self.committed_t.get(loader, 0.0) < self.history_t.get(loader, 0.0) * pace

    def _within_mix(self, loader: str, arrival: float) -> bool:
        """
        Whether the loader's committed tonnes are below its paced historical tonnes.
        """
        pace = min(1.0, (arrival + 1800.0) / self.inputs.horizon_s)
        allowed = self.history_t.get(loader, 0.0) * pace * (1.0 + self.mix_slack)
        return self.committed_t.get(loader, 0.0) + self._payload(loader) <= allowed + 1e-9

    def choose_dump(self, truck: str, t: float, loader: str, tons_t: float) -> str:
        """
        Destination that keeps the loader's historical hourly mix.
        """
        return self.mix.choose(loader, t)

    def on_warm_start(self, truck: str, loader: str) -> None:
        """
        Count the warm-start load in the loader's committed tonnes.
        """
        self.committed_t[loader] = self.committed_t.get(loader, 0.0) + self._payload(loader)

    def on_cycle_end(self, truck: str, t: float) -> None:
        """
        Nothing to update.
        """

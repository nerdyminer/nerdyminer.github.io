"""Discrete-event simulation of one shift of truck haulage.

Purpose: move every truck through empty travel, queue and spot at a loader, loading, loaded haul,
queue at the dump and dumping, with the decisions (which loader, which dump) delegated to a policy.
The physics is identical for every policy, so differences between policies are differences of
decisions only.

Process model:
    - Loaders serve one truck at a time (FIFO) and only inside their Listo windows. A queued truck
      spots while the previous truck loads, so the loader's occupation is ``loading_s`` and the spot
      is hidden whenever the truck waited at least ``spot_s`` (double-sided loading).
    - Waste dumps and stockpiles accept trucks in parallel (no queue: median historical queue 0 s).
    - The crusher has one dump position, a minimum of ``min_interval_s`` between dump starts and a hopper of
      ``hopper_t`` tonnes drained at ``drain_tph`` while the line runs (plant). A truck dumps when the
      dump position is free and the hopper has room for its payload. Starved time is running time with an
      empty hopper.
    - Trucks and loaders follow their historical Listo windows (exogenous). A truck's travel only
      advances inside its Listo windows: a break, refuelling or stop pauses the trip, as it held
      the truck in history. Trucks queued at a loader that stays not ready longer than
      ``reassign_after_s`` are freed for a new decision.

Random draws use common random numbers: each entity (loader, truck, dump) has its own stream keyed
by seed, shift and entity, so two policies give the same k-th draw to the same entity.
"""

import heapq
import zlib
from collections import deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from inputs import ShiftInputs
from timeline import advance, covered, next_ready

STOP = "__stop__"


@dataclass(frozen=True)
class CrusherParams:
    """
    Crusher dump position and hopper parameters (calibrated).
    """

    location: str
    drain_tph: float
    hopper_t: float
    min_interval_s: float


@dataclass
class LoadRecord:
    """
    One truck cycle as simulated; times in shift seconds.
    """

    truck: str
    loader: str
    origin: str
    t_assign: float
    empty_s: float
    t_arrive_loader: float = np.nan
    spot_s: float = np.nan
    loading_s: float = np.nan
    tons_t: float = np.nan
    queue_loader_s: float = np.nan
    t_load_start: float = np.nan
    t_full: float = np.nan
    dump: str | None = None
    haul_s: float = np.nan
    t_arrive_dump: float = np.nan
    queue_dump_s: float = np.nan
    t_dump_start: float = np.nan
    t_empty: float = np.nan


@dataclass
class SimResult:
    """
    Outcome of one shift under one policy.
    """

    loads: pd.DataFrame
    busy: dict[str, list[tuple[float, float]]]
    crusher_starved_s: float
    crusher_running_s: float
    crusher_tons_t: float
    stats: dict[str, float] = field(default_factory=dict)


class Streams:
    """
    Independent random streams per entity key (common random numbers across policies).
    """

    def __init__(self, seed: int, shift_id: int) -> None:
        self._seed = seed
        self._shift_id = shift_id
        self._generators: dict[str, np.random.Generator] = {}

    def get(self, key: str) -> np.random.Generator:
        """
        The generator of ``key``, created on first use from a stable hash.
        """
        if key not in self._generators:
            code = zlib.crc32(f"{self._seed}|{self._shift_id}|{key}".encode())
            self._generators[key] = np.random.default_rng(code)
        return self._generators[key]


class Roads:
    """
    Median travel seconds between places of one shift, as given by the pit road network.

    A move to the same place takes 60 s.
    """

    def __init__(self, inputs: ShiftInputs) -> None:
        self.inputs = inputs

    def seconds(self, origin: str, destination: str, loaded: bool) -> float:
        """
        Median travel seconds from ``origin`` to ``destination``.
        """
        if origin == destination:
            return 60.0
        inputs = self.inputs
        table = inputs.travel_loaded if loaded else inputs.travel_empty
        if (origin, destination) in table:
            return float(table[(origin, destination)])
        # Los traslados en vacío entre frentes recorren los caminos interiores del rajo.
        return float(inputs.travel_transfer[(origin, destination)])


class Engine:
    """
    Event-driven simulator of one shift; see the module docstring.
    """

    def __init__(
        self,
        inputs: ShiftInputs,
        policy,  # noqa: ANN001 (Policy protocol of policies)
        crusher: CrusherParams,
        seed: int,
        reassign_after_s: float,
    ) -> None:
        if crusher.hopper_t < max(rows[:, 2].max() for rows in inputs.loader_rows.values()):
            raise ValueError("Una carga no cabe en la tolva")
        self.inputs = inputs
        self.policy = policy
        self.crusher = crusher
        self.horizon = inputs.horizon_s
        self.reassign_after_s = reassign_after_s
        self.streams = Streams(seed, inputs.shift_id)
        self._events: list[tuple[float, int, str, str]] = []
        self._sequence = 0
        self.roads = Roads(inputs)
        self.records: list[LoadRecord] = []
        self.current: dict[str, LoadRecord] = {}
        self.location: dict[str, str] = dict(inputs.truck_start)
        self.loader_queue: dict[str, deque] = {loader_i: deque() for loader_i in inputs.loaders}
        self.loader_free_at: dict[str, float] = {loader_i: 0.0 for loader_i in inputs.loaders}
        self.busy: dict[str, list[tuple[float, float]]] = {
            loader_i: [] for loader_i in inputs.loaders
        }
        self.crusher_queue: deque = deque()
        self.dump_position_free_at = 0.0
        self.last_start = -np.inf
        self.hopper_level = 0.5 * crusher.hopper_t
        self.hopper_clock = 0.0
        self.starved_s = 0.0
        self.crusher_tons = 0.0
        policy.bind(self)

    # Event plumbing.

    def _push(self, t: float, kind: str, key: str) -> None:
        """
        Schedule an event; ties keep insertion order.
        """
        self._sequence += 1
        heapq.heappush(self._events, (t, self._sequence, kind, key))

    def run(self) -> SimResult:
        """
        Simulate the shift and return its loads and crusher statistics.
        """
        for truck_i in self.inputs.trucks:
            if truck_i in self.inputs.truck_first:
                self._warm_start(truck_i)
                continue
            start_i = next_ready(self.inputs.truck_ready[truck_i], 0.0)
            if start_i is not None and start_i < self.horizon:
                self._push(start_i, "free", truck_i)
        handlers = {
            "free": self._on_free,
            "arrive_loader": self._on_arrive_loader,
            "loader_check": self._on_loader_check,
            "load_done": self._on_load_done,
            "arrive_dump": self._on_arrive_dump,
            "crusher_try": self._on_crusher_try,
            "dump_done": self._on_dump_done,
        }
        while self._events:
            t_i, _, kind_i, key_i = heapq.heappop(self._events)
            if t_i > self.horizon:
                break
            handlers[kind_i](t_i, key_i)
        self._drain_hopper(self.horizon)
        loads = pd.DataFrame([record_i.__dict__ for record_i in self.records])
        return SimResult(
            loads=loads,
            busy=self.busy,
            crusher_starved_s=self.starved_s,
            crusher_running_s=covered(self.inputs.crusher_running, 0.0, self.horizon),
            crusher_tons_t=self.crusher_tons,
        )

    # Travel and sampling.

    def base_travel(self, origin: str, destination: str, loaded: bool) -> float:
        """
        Median travel seconds between two places (see :class:`Roads`).
        """
        return self.roads.seconds(origin, destination, loaded)

    def _travel(self, truck: str, t: float, origin: str, destination: str, loaded: bool) -> float:
        """
        Elapsed seconds of a trip started at ``t``: driving time paused outside Listo windows.

        Driving time is the base travel times the truck's log-normal noise draw; it accumulates
        only while the truck is Listo, so its non-ready time during the trip is added.
        """
        noise = self.streams.get(f"travel|{truck}").normal(0.0, self.inputs.travel_sigma)
        driving_s = self.base_travel(origin, destination, loaded) * float(np.exp(noise))
        end = advance(self.inputs.truck_ready[truck], t, driving_s)
        return end - t if np.isfinite(end) else self.horizon + 1.0 - t

    def _loader_row(self, loader: str) -> np.ndarray:
        """
        One joint ``(spot_s, loading_s, tons_t)`` draw for a loader.
        """
        rows = self.inputs.loader_rows[loader]
        return rows[self.streams.get(f"load|{loader}").integers(len(rows))]

    def _dump_seconds(self, dump: str) -> float:
        """
        One dumping-time draw for a dump (generic pool when the dump has no samples).
        """
        samples = self.inputs.dump_time.get(dump)
        if samples is None or len(samples) == 0:
            samples = self.inputs.dump_time["__generic__"]
        return float(samples[self.streams.get(f"dump|{dump}").integers(len(samples))])

    # Truck decisions and loader service.

    def _warm_start(self, truck: str) -> None:
        """
        Start a truck at its historical first loader and arrival (committed before the shift).
        """
        loader, arrival = self.inputs.truck_first[truck]
        self.current[truck] = LoadRecord(
            truck=truck,
            loader=loader,
            origin=self.location[truck],
            t_assign=0.0,
            empty_s=arrival,
        )
        self.policy.on_warm_start(truck, loader)
        self._push(arrival, "arrive_loader", truck)

    def _on_free(self, t: float, truck: str) -> None:
        """
        A truck is empty at ``self.location[truck]``: wait for Listo, then ask the policy.
        """
        ready = next_ready(self.inputs.truck_ready[truck], t)
        if ready is None or ready >= self.horizon:
            return
        if ready > t:
            self._push(ready, "free", truck)
            return
        origin = self.location[truck]
        loader = self.policy.choose_loader(truck, t, origin)
        if loader == STOP:
            return
        if loader is None:
            self._push(t + 60.0, "free", truck)
            return
        empty_s = self._travel(truck, t, origin, loader, loaded=False)
        self.current[truck] = LoadRecord(
            truck=truck,
            loader=loader,
            origin=origin,
            t_assign=t,
            empty_s=empty_s,
        )
        self._push(t + empty_s, "arrive_loader", truck)

    def _on_arrive_loader(self, t: float, truck: str) -> None:
        """
        Join the loader queue with a fresh loading draw.
        """
        record = self.current[truck]
        spot_s, loading_s, tons_t = self._loader_row(record.loader)
        record.t_arrive_loader = t
        record.spot_s = float(spot_s)
        record.loading_s = float(loading_s)
        record.tons_t = float(tons_t)
        self.loader_queue[record.loader].append(truck)
        self._serve(record.loader, t)

    def _on_loader_check(self, t: float, loader: str) -> None:
        """
        Re-examine a loader's queue (it became ready or free).
        """
        self._serve(loader, t)

    def _serve(self, loader: str, t: float) -> None:
        """
        Start the next truck at a free loader, or free the queue if the loader stays down.
        """
        queue = self.loader_queue[loader]
        if not queue or self.loader_free_at[loader] > t:
            return
        ready = next_ready(self.inputs.loader_ready[loader], t)
        if ready is None or ready - t > self.reassign_after_s:
            while queue:
                truck_i = queue.popleft()
                self.location[truck_i] = loader
                self.current.pop(truck_i, None)
                self._push(t, "free", truck_i)
            return
        if ready > t:
            self._push(ready, "loader_check", loader)
            return
        truck = queue.popleft()
        record = self.current[truck]
        load_start = max(t, record.t_arrive_loader + record.spot_s)
        record.t_load_start = load_start
        record.queue_loader_s = max(0.0, load_start - record.t_arrive_loader - record.spot_s)
        record.t_full = load_start + record.loading_s
        self.loader_free_at[loader] = record.t_full
        self.busy[loader].append((load_start, record.t_full))
        self._push(record.t_full, "load_done", truck)

    def _on_load_done(self, t: float, truck: str) -> None:
        """
        Loaded: the loader serves its next truck and the policy picks the dump.
        """
        record = self.current[truck]
        self._push(t, "loader_check", record.loader)
        dump = self.policy.choose_dump(truck, t, record.loader, record.tons_t)
        record.dump = dump
        record.haul_s = self._travel(truck, t, record.loader, dump, loaded=True)
        self.records.append(record)
        self._push(t + record.haul_s, "arrive_dump", truck)

    # Dumps and the crusher.

    def _on_arrive_dump(self, t: float, truck: str) -> None:
        """
        Dump in parallel at waste dumps and stockpiles; queue at the crusher.
        """
        record = self.current[truck]
        record.t_arrive_dump = t
        if record.dump == self.crusher.location:
            self.crusher_queue.append(truck)
            self._on_crusher_try(t, "")
            return
        record.queue_dump_s = 0.0
        record.t_dump_start = t
        self._push(t + self._dump_seconds(record.dump), "dump_done", truck)

    def _drain_hopper(self, t: float) -> None:
        """
        Drain the hopper from its last update to ``t`` and accumulate starved running time.
        """
        running_s = covered(self.inputs.crusher_running, self.hopper_clock, t)
        to_empty_s = self.hopper_level / self.crusher.drain_tph * 3600.0
        if running_s > to_empty_s:
            self.starved_s += running_s - to_empty_s
            self.hopper_level = 0.0
        else:
            self.hopper_level -= self.crusher.drain_tph * running_s / 3600.0
        self.hopper_clock = max(self.hopper_clock, t)

    def _on_crusher_try(self, t: float, _: str) -> None:
        """
        Start the head truck's dump when dump position, spacing and hopper room allow it.
        """
        if not self.crusher_queue or self.dump_position_free_at > t:
            return
        truck = self.crusher_queue[0]
        record = self.current[truck]
        earliest = max(t, self.last_start + self.crusher.min_interval_s)
        self._drain_hopper(t)
        level = (
            self.hopper_level
            - self.crusher.drain_tph * covered(self.inputs.crusher_running, t, earliest) / 3600.0
        )
        # All possible payloads fit in an empty hopper.
        excess_t = (
            max(level, 0.0) + min(record.tons_t, self.crusher.hopper_t) - self.crusher.hopper_t
        )
        start = earliest
        if excess_t > 1e-8:
            start = advance(
                self.inputs.crusher_running,
                earliest,
                excess_t / self.crusher.drain_tph * 3600.0,
            )
        if start > t:
            if np.isfinite(start):
                self._push(start, "crusher_try", "")
            return
        self.crusher_queue.popleft()
        self.hopper_level = min(self.hopper_level + record.tons_t, self.crusher.hopper_t)
        self.crusher_tons += record.tons_t
        self.last_start = t
        record.queue_dump_s = t - record.t_arrive_dump
        record.t_dump_start = t
        dumping_s = self._dump_seconds(self.crusher.location)
        self.dump_position_free_at = t + dumping_s
        self._push(t + dumping_s, "dump_done", truck)
        self._push(t + dumping_s, "crusher_try", "")

    def _on_dump_done(self, t: float, truck: str) -> None:
        """
        Empty: the truck is free at the dump.
        """
        record = self.current.pop(truck)
        record.t_empty = t
        self.location[truck] = record.dump
        self.policy.on_cycle_end(truck, t)
        self._on_free(t, truck)

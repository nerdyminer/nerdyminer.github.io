"""Pruebas de las identidades que sostienen el experimento."""

import unittest

import numpy as np

from experiment import TRUE, history, run
from lp_model import SlotInputs, solve_slot
from mine import MIX, make_shift
from plan import PlanSchedule
from policies import GreedyPolicy
from timeline import advance, covered, next_ready


class Checks(unittest.TestCase):
    def test_clock(self):
        windows = np.array([[0, 100], [160, 200]])
        self.assertEqual(advance(windows, 70, 45), 175)
        self.assertEqual(covered(windows, 70, 175), 45)
        self.assertEqual(next_ready(windows, 100), 160)
        self.assertTrue(np.isinf(advance(windows, 70, 72)))

    def test_slot(self):
        slot = SlotInputs(0, {"A": 4000}, {"B": 5000}, [("A", "B")], 6, 180)
        rates = solve_slot(slot, lambda i,j: 720, lambda j,i: 420, {"A": 180}, {"B": 120}, 1e9)
        self.assertAlmostEqual(rates["A", "B"], 2700)
        slot.fleet = 0
        self.assertEqual(solve_slot(slot, None, None, {}, {}, 1e9), {})

    def test_integral(self):
        plan = PlanSchedule.from_solutions([0, 900], [{("A", "B"): 2400}, {("A", "B"): 1200}])
        self.assertAlmostEqual(plan.target_loader("A", 1200), 700)

    def test_invalid_capacity(self):
        data = make_shift(9)
        with self.assertRaises(ValueError):
            run(data, GreedyPolicy(data, 600), (4000, 100), 42)

    def test_cycle(self):
        data, loads, stats = history(9)
        self.assertEqual(stats["loaded"], 422)
        self.assertEqual(stats["cycles"], 411)
        complete = loads.dropna(subset=["t_empty"])
        parts = complete[["empty_s", "queue_loader_s", "spot_s", "loading_s",
                          "haul_s", "queue_dump_s"]].sum(axis=1)
        np.testing.assert_allclose(parts, complete.t_dump_start - complete.t_assign)
        for i, trip in loads.groupby("loader"):
            self.assertTrue(trip.dump.isin(dict(MIX[i])).all())
            self.assertTrue((trip.t_load_start.values[1:] >= trip.t_full.values[:-1]).all())
        for _, truck in complete.groupby("truck"):
            self.assertTrue((truck.t_assign.values[1:] >= truck.t_empty.values[:-1]).all())
        dumps = loads.query("dump=='Planta'").t_dump_start.dropna().sort_values()
        self.assertTrue((dumps.diff().dropna() >= 72 - 1e-6).all())

    def test_seeds(self):
        data = make_shift(11)
        results = [run(data, GreedyPolicy(data, 600, .2), TRUE, 42)[1] for i in range(2)]
        self.assertEqual(results[0], results[1])


if __name__ == "__main__":
    unittest.main()

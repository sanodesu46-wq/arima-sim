import unittest

import numpy as np

import external as x
from predict import BETA, simulate


class TestExternal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.races = x.load_fields()

    def test_fields(self):
        self.assertEqual(
            set(self.races), {(y, k) for y in range(2010, 2026) for k in x.ORDER}
        )
        self.assertEqual(sum(map(len, self.races.values())), 1347)
        self.assertEqual(len({rows[0]["race_id"] for rows in self.races.values()}), 80)
        for (year, race), rows in self.races.items():
            self.assertEqual(sum(r["finish"] == "1" for r in rows), 1)
            self.assertEqual(len({r["no"] for r in rows}), len(rows))
            self.assertEqual(len({r["name"] for r in rows}), len(rows))
            for r in rows:
                self.assertEqual(r["race_id"], rows[0]["race_id"])
                self.assertTrue(r["race_id"].startswith(str(year)))
                self.assertTrue(float(r["odds"]) >= 1)
                if r["finish"].isdigit():
                    positions = list(map(int, r["positions"].split("-")))
                    self.assertEqual(len(positions), 4)
                    self.assertTrue(all(1 <= v <= len(rows) for v in positions))

    def test_no_target_results(self):
        for key, rows in self.races.items():
            without = dict(self.races)
            without[key] = [dict(r, finish="", positions="", odds="") for r in rows]
            self.assertEqual(
                x.before_race(self.races, *key), x.before_race(without, *key)
            )
            year, race = key
            earlier = {
                (year, k): self.races[year, k]
                for k in x.ORDER[: x.ORDER.index(race) + 1]
            }
            self.assertEqual(
                x.before_race(self.races, *key), x.before_race(earlier, *key)
            )

    def test_selection_uses_only_training(self):
        train = {
            key: [dict(r, odds="") for r in rows]
            for key, rows in self.races.items()
            if key[0] < 2020
        }
        self.assertEqual(len(train), 50)
        self.assertEqual(x.select_beta(train), BETA)
        self.assertEqual(x.select_beta(self.races), BETA)

    def test_rating_matches_simulator(self):
        key = (2025, "jc")
        horses, past = x.before_race(self.races, *key)
        p, _ = simulate(horses, past, 50, 123, model="rating", probabilities=True)
        np.testing.assert_allclose(p, x.rating_prob(self.races[key], BETA))

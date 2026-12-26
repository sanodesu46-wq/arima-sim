import unittest
import numpy as np
import predict as p
from backtest import inputs, scenarios


class TestForecast(unittest.TestCase):
    def test_years(self):
        for year in range(2010, 2026):
            rows = p.history(year)
            self.assertEqual(sum(r["finish"] == "1" for r in rows), 1)
            self.assertEqual(len(rows), {2010: 15, 2011: 13, 2024: 15}.get(year, 16))
            self.assertEqual(
                inputs(rows), inputs([dict(r, finish="", odds="") for r in rows])
            )
        for h, r in zip(p.field(), p.history(2026), strict=True):
            self.assertEqual((h["name"], h["rating"]), (r["name"], int(r["rating"])))

    def test_markets(self):
        horses = p.field()
        a, pace = p.run(horses, [], 25001, pace=2)
        np.testing.assert_equal(pace, [0, 0, 1])
        np.testing.assert_equal(a, p.run(horses, [], 25001, pace=2)[0])
        m = p.markets(a)
        for k, n in [
            ("単勝", 1),
            ("連対", 2),
            ("複勝", 3),
            ("馬連", 2),
            ("ワイド", 6),
            ("3連単", 1),
        ]:
            self.assertAlmostEqual(m[k].sum(), n)
        np.testing.assert_allclose(m["ワイド"].sum(1), 2 * m["複勝"])
        quotes = list(p.diagnostics(m, {"単勝": {"1": 100, "2": 1}}, 25001))
        self.assertGreater(quotes[0][-1], 0)
        self.assertLess(quotes[1][-1], 0)
        self.assertIsNone(next(p.diagnostics(m, {"3連単": {"1-2-3": 50}}, 10))[-1])
        with self.assertRaises(ValueError):
            list(p.diagnostics(m, {"馬連": {"1-1": 20}}, 25001))

    def test_form(self):
        blank = dict.fromkeys(p.FORM, "")
        self.assertTrue(p.features(blank)["unknown_position"])
        lead = p.features(dict(blank, haruten="1/15/1/1/1/1"))
        self.assertGreater(lead["sustain"], 0)
        self.assertGreater(lead["stamina"], 0)
        fade = p.features(dict(blank, jc="11/11/1/1/1/1"))
        self.assertAlmostEqual(fade["sustain"], -0.45 / 2)
        self.assertEqual(fade["distance"], 0)
        self.assertEqual(lead["style"], "逃げ")

    def test_history(self):
        for year in range(2010, 2027):
            for row in p.history(year):
                if year < 2026:
                    self.assertGreaterEqual(float(row["odds"]), 1)
                for k in p.FORM:
                    if row[k]:
                        rank, n, *positions = map(int, row[k].split("/"))
                        self.assertEqual(len(positions), 4)
                        self.assertTrue(all(1 <= i <= n for i in [rank, *positions]))

    def test_conditional(self):
        horses = p.field()
        prob, _ = p.simulate(horses, [], 25000, 42, probabilities=True)
        counts, _ = p.run(horses, [], 25000, 42)
        np.testing.assert_allclose(prob, p.markets(counts)["単勝"], atol=0.009)
        self.assertAlmostEqual(sum(prob), 1)

    def test_scenarios(self):
        horses = p.field()
        rows = list(scenarios(horses, 500))
        self.assertEqual(len({tuple(r[:3]) for r in rows}), 32)
        for row in rows:
            self.assertAlmostEqual(sum(row[4:]), 1)
            self.assertEqual(row[3], horses[np.argmax(row[4:])]["name"])
        self.assertNotEqual(rows[0][4:], rows[1][4:])

    def test_pressure(self):
        horses = p.field()
        _, base = p.run(horses, [], 5000)
        _, high = p.run([dict(h, style="逃げ", pos_early=0) for h in horses], [], 5000)
        self.assertGreater(high[2], base[2])
        with self.assertRaises(ValueError):
            p.field({"1": {"body": 2}})

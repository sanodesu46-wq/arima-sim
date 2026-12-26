import unittest
import numpy as np
import predict as p
from backtest import inputs


class TestForecast(unittest.TestCase):
    def test_years(self):
        for year in range(2015, 2026):
            rows = p.history(year)
            self.assertEqual(sum(r["finish"] == "1" for r in rows), 1)
            self.assertEqual(len(rows), 15 if year == 2024 else 16)
            self.assertEqual(inputs(rows), inputs([dict(r, finish="") for r in rows]))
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
        bets = p.value_bets(m, {"単勝": {"1": 100, "2": 1}})
        self.assertEqual([b[2] for b in bets], ["1"])
        with self.assertRaises(ValueError):
            p.value_bets(m, {"馬連": {"1-1": 20}})

    def test_pressure(self):
        horses = p.field()
        _, base = p.run(horses, [], 5000)
        _, high = p.run([dict(h, style="逃げ", pos_early=0) for h in horses], [], 5000)
        self.assertGreater(high[2], base[2])
        with self.assertRaises(ValueError):
            p.field({"1": {"body": 2}})

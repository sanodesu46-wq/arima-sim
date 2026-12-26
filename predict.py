"""第71回有馬記念(2026-12-27 中山芝2500m) 1万回シミュレーション。オッズは使わない。

使い方: python3 predict.py [--sims 10000] [--going 良|稍重|重] [--pace スロー|平均|ハイ]
"""
import argparse
import collections
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
PACES, GOINGS = ["スロー", "平均", "ハイ"], ["良", "稍重", "重"]

# ---- 仮定値(根拠はREADME)。検証済みの係数ではなく、人が決めた値 ----
BETA = 0.13                          # レーティング1ポイントの効き
MARE_ALLOWANCE = 4                   # 牝馬の斤量2kg差ぶん
H2H_SIGMA = 0.5                      # 対戦成績で強さを動かす幅
PACE_PROB = [0.25, 0.45, 0.30]
GOING_PROB = [0.30, 0.60, 0.10]
PACE_EFFECT = np.array([0.9, 0.3, -0.5])     # +は前の馬に有利
WET_SCALE = np.array([0.0, 0.5, 1.0])
INNER_SCALE = np.array([0.3, 1.0, 1.0])


def load(name):
    return json.loads((HERE / "data" / name).read_text(encoding="utf-8"))


def fit_strength(prior, races):
    """レーティング由来の事前値を、着順(Plackett-Luce)で補正する。"""
    t = prior.copy()
    for _ in range(20000):
        g = -(t - prior) / H2H_SIGMA**2
        for w, order in races:
            for k in range(len(order) - 1):
                rest = order[k:]
                p = np.exp(t[rest])
                g[order[k]] += w
                g[rest] -= w * p / p.sum()
        t += 0.02 * g
    assert abs(g).max() < 1e-6, "収束していません"
    return t - np.log(np.exp(t).sum())


def jockey_effect(horses):
    """中山芝2500mの複勝率。騎乗数が少ないほど平均に寄せる。"""
    rides = np.array([h["jockey_rides"] for h in horses], float)
    top3 = np.array([h["jockey_top3"] or 0 for h in horses])
    base = (rides * top3).sum() / rides.sum()
    logit = lambda x: np.log(x / (1 - x))
    eff = 0.35 * (logit((rides * top3 + 40 * base) / (rides + 40)) - logit(base))
    return eff - 0.08 * np.array([h["jockey_change"] for h in horses])


def simulate(horses, races, sims, seed, going=None, pace=None):
    col = lambda k: np.array([h[k] for h in horses], float)
    gate, early, corner4 = col("no"), col("pos_early"), col("pos_corner4")
    prior = BETA * (col("rating") + MARE_ALLOWANCE * col("mare"))
    prior -= np.log(np.exp(prior).sum())
    strength = fit_strength(prior, races)
    fixed = col("nakayama") + col("workout") + col("rotation_age") + jockey_effect(horses)

    rng, shape = np.random.default_rng(seed), (sims, len(horses))
    pc = rng.choice(3, sims, p=PACE_PROB)
    gd = rng.choice(3, sims, p=GOING_PROB)
    if pace is not None:
        pc[:] = pace
    if going is not None:
        gd[:] = going
    e = early + rng.normal(0, 0.08, shape) + 0.004 * (gate - 8.5)
    c = corner4 + (e - early) * 0.6 + rng.normal(0, 0.07, shape)
    bias = PACE_EFFECT[pc][:, None] + rng.normal(0, 0.3, (sims, 1))
    f = bias * (0.5 - 0.5 * (e + c))                                  # 展開 x 位置取り
    f -= 0.10 * ((gate >= 13) & (early < 0.6))                        # 外枠から前へ行くロス
    f -= 0.06 * INNER_SCALE[gd][:, None] * (gate <= 4)                # 内の傷み
    f -= 0.7 * (rng.random(shape) < np.where((gate <= 6) & (early >= 0.7), 0.15, 0.04))  # 包まれる不利
    f += 0.5 * WET_SCALE[gd][:, None] * col("wet") + fixed
    score = strength + f + rng.gumbel(size=shape)                     # その日の運
    return np.argsort(-score, 1), pc, gd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--going", choices=GOINGS)
    ap.add_argument("--pace", choices=PACES)
    ap.add_argument("--save", action="store_true", help="results/ にCSVを書き出す")
    a = ap.parse_args()
    horses = load("entries.json")
    races = [(r["weight"], [n - 1 for n in r["order"]]) for r in load("head_to_head.json")]
    order, _, _ = simulate(horses, races, a.sims, a.seed,
                           GOINGS.index(a.going) if a.going else None,
                           PACES.index(a.pace) if a.pace else None)
    rank = np.argsort(order, 1)
    win, top3 = (rank == 0).mean(0), (rank < 3).mean(0)
    rows = [[h["no"], h["name"], h["jockey"], h["style"], f"{win[i]:.4f}", f"{top3[i]:.4f}"]
            for i, h in enumerate(horses)]
    rows.sort(key=lambda r: -float(r[4]))
    head = ["馬番", "馬名", "騎手", "脚質", "勝率", "3着内率"]
    for r in [head] + rows:
        print("\t".join(map(str, r)))
    tri = collections.Counter(tuple(int(i) + 1 for i in o) for o in order[:, :3])
    print("\n3連単 上位5点:", [("-".join(map(str, k)), v) for k, v in tri.most_common(5)])
    if a.save:
        (HERE / "results").mkdir(exist_ok=True)
        with open(HERE / "results" / "win_rates.csv", "w", newline="", encoding="utf-8-sig") as fp:
            csv.writer(fp).writerows([head] + rows)


if __name__ == "__main__":
    main()

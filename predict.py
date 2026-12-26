"""有馬記念の順位シミュレーション。"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
PACES, GOINGS = ["スロー", "平均", "ハイ"], ["良", "稍重", "重"]

# ---- 仮定値(根拠はREADME)。検証済みの係数ではなく、人が決めた値 ----
BETA = 0.13  # レーティング1ポイントの効き
MARE_ALLOWANCE = 4  # 牝馬の斤量2kg差ぶん
H2H_SIGMA = 0.5  # 対戦成績で強さを動かす幅
GOING_PROB = [0.30, 0.60, 0.10]
PACE_EFFECT = np.array([0.9, 0.3, -0.5])  # +は前の馬に有利
WET_SCALE = np.array([0.0, 0.5, 1.0])
INNER_SCALE = np.array([0.3, 1.0, 1.0])


def load(name):
    return json.loads((HERE / "data" / name).read_text(encoding="utf-8"))


def fit_strength(prior, races):
    """レーティング由来の事前値を、着順(Plackett-Luce)で補正する。"""
    t = prior.copy()
    for _ in range(2000):
        g = -(t - prior) / H2H_SIGMA**2
        for w, order in races:
            for k in range(len(order) - 1):
                rest = order[k:]
                p = np.exp(t[rest])
                g[order[k]] += w
                g[rest] -= w * p / p.sum()
        if abs(g).max() < 1e-8:
            break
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


FORM = ("takara", "kikka", "jc")


def history(year):
    with (HERE / "data/history.csv").open(encoding="utf8") as f:
        return [r for r in csv.DictReader(f) if int(r["year"]) == year]


def features(row):
    """同年の先行G1。未出走と通過順欠損は中立に縮小。"""
    runs = {k: list(map(int, row[k].split("/"))) for k in FORM if row[k]}
    performance = {k: 1 - 2 * (v[0] - 1) / (v[1] - 1) for k, v in runs.items()}
    corners = [v for v in runs.values() if len(v) == 6]

    def position(i):
        return np.mean([(v[i] - 1) / (v[1] - 1) for v in corners]) if corners else 0.5

    # 2角からゴールまでの進出と4角以降の失速を区別
    sustain = sum((v[3] - v[0] - max(0, v[0] - v[5])) / v[1] for v in corners)
    distance = performance.get("takara", 0) + performance.get("jc", 0)
    return dict(
        pos_early=position(2),
        pos_corner4=position(5),
        distance=distance / 2,
        stamina=performance.get("kikka", 0),
        sustain=sustain / (1 + len(corners)),
        recent=performance.get("jc", 0),
    )


def field(day=None):
    horses = load("entries.json")
    rows = {r["name"]: r for r in history(2026)}
    day = day or {}
    if set(day) - {str(h["no"]) for h in horses}:
        raise ValueError("未知の馬番")
    for h in horses:
        for key, value in features(rows[h["name"]]).items():
            h.setdefault(key, value)
        for key, value in day.get(str(h["no"]), {}).items():
            if (
                key
                not in (
                    "tight",
                    "hill",
                    "fatigue",
                    "body",
                    "paddock",
                    "pedigree",
                    "distance",
                    "stamina",
                    "sustain",
                    "recent",
                )
                or not -1 <= value <= 1
            ):
                raise ValueError((key, value))
            h[key] = value
    return horses


def simulate(horses, races, sims, seed, going=None, pace=None, model="full", h2h=0.5):
    col = lambda k: np.array([h.get(k, 0) for h in horses], float)
    gate, early, corner = map(col, ("no", "pos_early", "pos_corner4"))
    prior = BETA * (col("rating") + MARE_ALLOWANCE * col("mare"))
    prior -= np.log(np.exp(prior).sum())
    strength = prior.copy()
    if model != "rating":
        if h2h:
            strength = fit_strength(prior, [(w * h2h, o) for w, o in races])
        if "jockey_rides" in horses[0]:
            strength += 0.5 * (jockey_effect(horses) + col("nakayama"))
        strength += col("workout") + col("rotation_age")
        strength += (
            0.05 * col("distance") + 0.03 * col("recent") + 0.04 * col("pedigree")
        )
        strength += 0.08 * (
            col("tight") + col("hill") + col("body") + col("paddock") - col("fatigue")
        )
    rng = np.random.default_rng(seed)
    shape = sims, len(horses)
    gd = rng.choice(3, sims, p=GOING_PROB)
    if going is not None:
        gd.fill(going)
    e = np.clip(early + rng.normal(0, 0.08, shape) + 0.004 * (gate - 8.5), 0, 1)
    c = np.clip(corner + 0.6 * (e - early) + rng.normal(0, 0.07, shape), 0, 1)
    # 逃げ宣言と発馬から先頭争いに加わる頭数を抽選
    front = np.array([h.get("style") == "逃げ" for h in horses])
    challengers = (e < 0.18) & (rng.random(shape) < np.where(front, 0.85, 0.35))
    pressure = challengers.sum(1) + rng.normal(0, 0.85, sims)
    pc = np.digitize(pressure, [1.15, 2.5])
    if pace is not None:
        pc.fill(pace)
    score = strength + rng.gumbel(size=shape)
    if model == "full":
        bias = PACE_EFFECT[pc, None] + rng.normal(0, 0.3, (sims, 1))
        score += bias * (0.5 - 0.5 * (e + c))
        wide = np.maximum(gate - 10, 0) / 6
        score -= 0.12 * wide * (1 - e) * (1 - 0.4 * col("tight"))
        score -= 0.06 * INNER_SCALE[gd, None] * (gate <= 4)
        trapped = np.where((gate <= 6) & (early >= 0.7), 0.15, 0.04)
        score -= 0.7 * (rng.random(shape) < trapped)
        score += 0.5 * WET_SCALE[gd, None] * col("wet")
        effort = 0.4 + 0.35 * pc[:, None] + 0.25 * WET_SCALE[gd, None]
        score += effort * (
            0.09 * col("stamina") + 0.16 * col("sustain") - 0.10 * np.maximum(e - c, 0)
        )
        score -= 0.08 * challengers * (pc[:, None] == 2)
    return np.argsort(-score, 1), pc, gd


def run(horses, races, sims=100000, seed=20261227, **kwargs):
    if sims < 1:
        raise ValueError("sims must be positive")
    n = len(horses)
    counts = np.zeros((n, n, n), dtype=np.int64)
    pace = np.zeros(3, dtype=int)
    for start in range(0, sims, 25000):
        order, pc, _ = simulate(
            horses, races, min(25000, sims - start), seed + start, **kwargs
        )
        np.add.at(counts, tuple(order[:, :3].T), 1)
        pace += np.bincount(pc, minlength=3)
    return counts / sims, pace / sims


def markets(p):
    win = p.sum((1, 2))
    pair = p.sum(2)
    wide = pair + p.sum(1) + p.sum(0)
    return {
        "単勝": win,
        "連対": win + pair.sum(0),
        "複勝": win + pair.sum(0) + p.sum((0, 1)),
        "馬連": pair + pair.T,
        "ワイド": wide + wide.T,
        "3連単": p,
    }


def value_bets(markets, odds):
    bets = []
    for kind, quotes in odds.items():
        if kind == "連対":
            raise ValueError(kind)
        for key, price in quotes.items():
            idx = tuple(int(x) - 1 for x in key.split("-"))
            table = markets[kind]
            if (
                len(set(idx)) != len(idx)
                or len(idx) != table.ndim
                or min(idx) < 0
                or max(idx) >= len(table)
                or not np.isfinite(price)
                or price < 1
            ):
                raise ValueError(key)
            ev = table[idx] * price - 1
            if ev > 0:
                bets.append((ev, kind, key))
    return sorted(bets, reverse=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int)
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--going", choices=GOINGS)
    ap.add_argument("--pace", choices=PACES)
    ap.add_argument("--h2h", type=float, choices=[0, 0.5, 1], default=0.5)
    ap.add_argument(
        "--ticket", choices=["単勝", "複勝", "馬連", "ワイド", "3連単"], default="単勝"
    )
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--day", type=Path)
    ap.add_argument("--odds", type=Path)
    a = ap.parse_args()
    read = lambda path: json.loads(path.read_text(encoding="utf8")) if path else {}
    horses = field(read(a.day))
    races = [
        (r["weight"], [n - 1 for n in r["order"]]) for r in load("head_to_head.json")
    ]
    odds = read(a.odds)
    sizes = {"馬連": 500000, "ワイド": 500000, "3連単": 1000000}
    sims = (
        a.sims
        if a.sims is not None
        else max(sizes.get(k, 100000) for k in [a.ticket, *odds])
    )
    p, pace = run(
        horses,
        races,
        sims,
        a.seed,
        h2h=a.h2h,
        going=GOINGS.index(a.going) if a.going else None,
        pace=PACES.index(a.pace) if a.pace else None,
    )
    m = markets(p)
    print(sims, "回", dict(zip(PACES, pace.round(4).tolist())))
    rows = [
        ["馬番", "馬名", "騎手", "脚質", "勝率", "3着内率", "連対率", "単勝理論オッズ"]
    ]
    for i in np.argsort(-m["単勝"]):
        h = horses[i]
        win = m["単勝"][i]
        rows.append(
            [
                h["no"],
                h["name"],
                h["jockey"],
                h["style"],
                *[f"{m[k][i]:.6f}" for k in ("単勝", "複勝", "連対")],
                f"{1/win:.2f}" if win else "",
            ]
        )
    for row in rows:
        print(*row, sep="\t")
    table = m[a.ticket]
    if table.ndim == 2:
        table = np.triu(table, 1)
    for j in np.argsort(-table.ravel())[:5]:
        if table.flat[j]:
            print(
                a.ticket,
                "-".join(str(x + 1) for x in np.unravel_index(j, table.shape)),
                f"{table.flat[j]:.5%}",
            )
    if odds:
        bets = value_bets(m, odds)
        print("期待収益率が正の候補", len(bets))
        for ev, k, key in bets:
            print(k, key, f"{ev:+.2%}")
    if a.save:
        (HERE / "results").mkdir(exist_ok=True)
        with (HERE / "results/win_rates.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()

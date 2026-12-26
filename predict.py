"""有馬記念の順位シミュレーション。"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
PACES, GOINGS = ["スロー", "平均", "ハイ"], ["良", "稍重", "重"]

# ---- 仮定値(根拠はREADME)。βは他GⅠで選定、他の係数は手動 ----
BETA = 0.20  # レーティング1ポイントの効き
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


FORM = ("takara", "kikka", "jc", "haruten", "derby", "shuka")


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

    # 4角までの進出、直線の順位変動、前方維持を別々に集計。
    # 先頭を維持した場合も評価し、同じ後退は一度しか数えない。
    scale = 1 + len(corners)
    move = sum((v[3] - v[5]) / (v[1] - 1) for v in corners) / scale
    finish = sum((v[5] - v[0]) / (v[1] - 1) for v in corners) / scale
    hold = (
        sum(max(0, 1 - 2 * (max(v[3], v[5], v[0]) - 1) / (v[1] - 1)) for v in corners)
        / scale
    )
    long_runs = [performance[k] for k in ("haruten", "kikka") if k in runs]
    early = position(2)
    return dict(
        pos_early=early,
        pos_corner4=position(5),
        unknown_position=not corners,
        style="逃げ" if early <= 0.08 else "その他",
        distance=performance.get("takara", 0),
        stamina=sum(long_runs) / (1 + len(long_runs)),
        sustain=0.35 * move + 0.45 * finish + 0.20 * hold,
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
        h["unknown_position"] = False  # entries.json に脚質・位置の指定あり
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


def simulate(
    horses,
    races,
    sims,
    seed,
    going=None,
    pace=None,
    model="full",
    h2h=0,
    beta=BETA,
    components=None,
    probabilities=False,
):
    col = lambda k: np.array([h.get(k, 0) for h in horses], float)
    gate, early, corner = map(col, ("no", "pos_early", "pos_corner4"))
    prior = beta * (col("rating") + MARE_ALLOWANCE * col("mare"))
    prior -= np.log(np.exp(prior).sum())
    strength = prior.copy()
    if components is None:
        components = {
            "rating": set(),
            "fixed": {"fixed"},
            "full": {"fixed", "gate", "position", "pace", "stamina", "sustain", "wet"},
        }[model]
    if "fixed" in components:
        if h2h:
            strength = fit_strength(prior, [(w * h2h, o) for w, o in races])
        if "jockey_rides" in horses[0]:
            strength += 0.5 * (jockey_effect(horses) + col("nakayama"))
        strength += col("workout") + col("rotation_age")
        strength += (
            0.02 * col("distance") + 0.02 * col("recent") + 0.04 * col("pedigree")
        )
        strength += 0.08 * (
            col("tight") + col("hill") + col("body") + col("paddock") - col("fatigue")
        )
    rng = np.random.default_rng(seed)
    shape = sims, len(horses)
    gd = rng.choice(3, sims, p=GOING_PROB)
    if going is not None:
        gd.fill(going)
    # 通過順の欠測は毎試行で分位を抽選。序盤と4角の相関を保つ。
    unknown = col("unknown_position").astype(bool)
    start = np.where(unknown, rng.random(shape), early)
    turn = np.where(unknown, start, corner)
    offset = 0.004 * (gate - 8.5) if "gate" in components else 0
    e = np.clip(start + rng.normal(0, 0.08, shape) + offset, 0, 1)
    c = np.clip(turn + 0.6 * (e - start) + rng.normal(0, 0.07, shape), 0, 1)
    front = np.where(unknown, start <= 0.08, [h.get("style") == "逃げ" for h in horses])
    challengers = (e < 0.18) & (rng.random(shape) < np.where(front, 0.85, 0.35))
    pressure = challengers.sum(1) + rng.normal(0, 0.85, sims)
    pc = np.digitize(pressure, [1.15, 2.5])
    if pace is not None:
        pc.fill(pace)
    # 各比較で共通の乱数を使用
    bias_noise = rng.normal(0, 0.3, (sims, 1))
    blocked = rng.random(shape)
    score = np.broadcast_to(strength, shape).copy()
    if "position" in components:
        bias = (
            PACE_EFFECT[pc, None] + bias_noise
            if "pace" in components
            else PACE_EFFECT[1]
        )
        score += bias * (0.5 - 0.5 * (e + c))
        score -= 0.10 * np.maximum(e - c, 0)
    if "pace" in components:
        score -= 0.08 * challengers * (pc[:, None] == 2)
    if "gate" in components:
        wide = np.maximum(gate - 10, 0) / 6
        score -= 0.12 * wide * (1 - e) * (1 - 0.4 * col("tight"))
        score -= 0.06 * INNER_SCALE[gd, None] * (gate <= 4)
        score -= 0.7 * (blocked < np.where((gate <= 6) & (start >= 0.7), 0.15, 0.04))
    if "wet" in components:
        score += 0.5 * WET_SCALE[gd, None] * col("wet")
    effort = 0.4 + 0.35 * pc[:, None] + 0.25 * WET_SCALE[gd, None]
    if "stamina" in components:
        score += effort * 0.09 * col("stamina")
    if "sustain" in components:
        score += effort * 0.12 * col("sustain")
    if probabilities:
        # Gumbel最大値の選択確率を条件付きで積分。単勝評価の乱数誤差を削減。
        weights = np.exp(score - score.max(1, keepdims=True))
        return (weights / weights.sum(1, keepdims=True)).mean(0), np.bincount(
            pc, minlength=3
        ) / sims
    score += rng.gumbel(size=shape)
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


def diagnostics(markets, odds, sims):
    seen = set()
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
            canonical = (kind, tuple(sorted(idx)) if table.ndim == 2 else idx)
            if canonical in seen:
                raise ValueError("重複した組み合わせ")
            seen.add(canonical)
            prob = table[idx]
            hits = round(prob * sims)
            ev = prob * price - 1 if hits >= 30 else None
            yield kind, key, prob, 1 / price, np.sqrt(
                prob * (1 - prob) / sims
            ), hits, ev


def direct_races():
    return [
        (r["weight"], [n - 1 for n in r["order"]]) for r in load("head_to_head.json")
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int)
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--going", choices=GOINGS)
    ap.add_argument("--pace", choices=PACES)
    ap.add_argument("--h2h", type=float, choices=[0, 0.5, 1], default=0)
    ap.add_argument(
        "--ticket", choices=["単勝", "複勝", "馬連", "ワイド", "3連単"], default="単勝"
    )
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--day", type=Path)
    ap.add_argument("--odds", type=Path)
    ap.add_argument("--beta", type=float, default=BETA)
    a = ap.parse_args()
    if not 0.1 <= a.beta <= 0.3:
        ap.error("beta は 0.10〜0.30")
    read = lambda path: json.loads(path.read_text(encoding="utf8")) if path else {}
    horses = field(read(a.day))
    races = direct_races()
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
        beta=a.beta,
        going=GOINGS.index(a.going) if a.going else None,
        pace=PACES.index(a.pace) if a.pace else None,
    )
    print(
        f"β={a.beta:g} 直接対決倍率={a.h2h:g}（条件別の勝率は results/scenarios.csv）"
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
        print(
            "将来の収益性は未検証。有馬記念16戦の標準設定の単勝回収率は4.75%。購入推奨ではありません。標準誤差は抽選のばらつきのみ。"
        )
        if "単勝" in odds:
            print(
                "他GⅠの評価30戦では、単勝50倍以上の235頭は標準設定で計7.65勝の予測に対して実績0勝。"
            )
        print("券種 組 確率 損益分岐確率 標準誤差 出現回数 期待収益率")
        for k, key, prob, threshold, se, hits, ev in diagnostics(m, odds, sims):
            print(
                k,
                key,
                f"{prob:.5%}",
                f"{threshold:.5%}",
                f"{se:.5%}",
                hits,
                "非表示（30回未満）" if ev is None else f"{ev:+.2%}",
            )
    if a.save:
        (HERE / "results").mkdir(exist_ok=True)
        with (HERE / "results/win_rates.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()

"""有馬記念を除く中長距離GⅠで能力係数を選定し、時系列で評価する。"""

import csv
from collections import defaultdict

import numpy as np

from backtest import BETAS, estimate, inputs, write
from predict import BETA, FORM, HERE, MARE_ALLOWANCE

# 各年の開催順。秋華賞と有馬記念は外部評価データに含めない。
ORDER = ("haruten", "derby", "takara", "kikka", "jc")
SPLIT = 2020
OLD = 0.16


def load_fields():
    races = defaultdict(list)
    with (HERE / "data/other_g1.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            races[int(r["year"]), r["race"]].append(r)
    return dict(races)


def before_race(races, year, race):
    """当該競走からは事前情報だけを抽出。先行競走は同年のものに限定。"""
    starters = []
    for row in races[year, race]:
        horse = dict.fromkeys(FORM, "")
        for key in ("no", "rating", "mare"):
            horse[key] = row[key]
        starters.append(horse)
    index = {r["name"]: h for r, h in zip(races[year, race], starters, strict=True)}
    for previous in ORDER[: ORDER.index(race)]:
        past = races[year, previous]
        for row in past:
            if row["name"] in index and row["finish"].isdigit():
                index[row["name"]][previous] = "/".join(
                    [row["finish"], str(len(past)), *row["positions"].split("-")]
                )
    return inputs(starters)


def rating_prob(rows, beta):
    ratings = np.array(
        [int(r["rating"] or 110) + MARE_ALLOWANCE * int(r["mare"]) for r in rows]
    )
    p = np.exp(beta * (ratings - ratings.max()))
    return p / p.sum()


def winner(rows):
    return [r["finish"] for r in rows].index("1")


def select_beta(races):
    # オッズや評価期間の着順を選定に使わない
    train = [rows for (year, _), rows in races.items() if year < SPLIT]
    return min(
        BETAS,
        key=lambda b: np.mean(
            [-np.log(rating_prob(rows, b)[winner(rows)]) for rows in train]
        ),
    )


def metrics(p, w, odds):
    positive = p * odds > 1
    return (
        -np.log(p[w]),
        1 - 2 * p[w] + p @ p,
        int(p.argmax() == w),
        int(positive.sum()),
        int(positive[w]),
        odds[w] if positive[w] else 0,
    )


def main():
    races = load_fields()
    chosen = select_beta(races)
    print("2010〜2019年の能力モデルで選定したβ", chosen)
    if chosen != BETA:
        raise ValueError(
            "選定値が標準値と異なります。データと標準設定を確認してください"
        )
    scores = defaultdict(list)
    bands = defaultdict(list)
    for (year, race), rows in races.items():
        horses, past = before_race(races, year, race)
        w = winner(rows)
        odds = np.array([float(r["odds"]) for r in rows])
        probs = {("rating", b): rating_prob(rows, b) for b in BETAS}
        for b in (OLD, chosen):
            probs["full", b], _ = estimate(
                horses, past, int(rows[0]["race_id"]), going=0, beta=b
            )
        probs["market", 0] = (1 / odds) / (1 / odds).sum()
        period = "2010-2019" if year < SPLIT else "2020-2025"
        for (model, beta), p in probs.items():
            m = metrics(p, w, odds)
            for key in ("all", race):
                scores[period, key, model, beta].append(m)
            if year >= SPLIT and model == "full":
                for i, price in enumerate(odds):
                    bucket = int(np.searchsorted([5, 10, 30, 50], price, side="right"))
                    bands[beta, bucket].append((p[i], int(i == w)))
    summary = []
    for group, values in sorted(scores.items()):
        loss, brier, wins, stakes, hits, paid = np.array(values).T
        summary.append(
            [
                *group,
                len(values),
                round(loss.mean(), 6),
                round(brier.mean(), 6),
                int(wins.sum()),
                int(stakes.sum()),
                int(hits.sum()),
                round(paid.sum() / stakes.sum(), 5) if stakes.sum() else "",
            ]
        )
    write(
        "external.csv",
        [
            "years",
            "race",
            "model",
            "beta",
            "races",
            "log_loss",
            "brier",
            "wins",
            "stakes",
            "hits",
            "return_ratio",
        ],
        summary,
    )
    names = ["<5", "5-<10", "10-<30", "30-<50", "50+"]
    write(
        "external_odds.csv",
        ["beta", "final_odds", "runners", "expected_wins", "actual_wins"],
        [
            [
                b,
                names[i],
                len(group),
                round(sum(p for p, _ in group), 5),
                sum(w for _, w in group),
            ]
            for (b, i), group in sorted(bands.items())
        ],
    )


if __name__ == "__main__":
    main()

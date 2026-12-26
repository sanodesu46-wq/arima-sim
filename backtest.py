"""有馬記念の年別比較。各年の結果は評価時だけ使用。"""

import csv
import numpy as np
from predict import (
    HERE,
    FORM,
    features,
    history,
    simulate,
    BETA,
    field,
    direct_races,
    PACES,
    GOINGS,
)


def inputs(rows):
    horses = []
    for row in rows:
        horses.append(
            dict(
                no=int(row["no"]),
                rating=int(row["rating"] or 110),
                mare=int(row["mare"]),
                **features(row),
            )
        )
    races = []
    for k in FORM:
        pairs = sorted((int(r[k].split("/")[0]), i) for i, r in enumerate(rows) if r[k])
        races.append((0.7 if k == "takara" else 1, [i for _, i in pairs]))
    return horses, races


BETAS = (0.10, 0.13, 0.16, 0.20, 0.25, 0.30)
FULL = {"fixed", "gate", "position", "pace", "stamina", "sustain", "wet"}
CASES = {
    "rating": set(),
    "fixed": {"fixed"},
    "gate": {"gate"},
    "position": {"position"},
    "position_pace": {"position", "pace"},
    "stamina": {"stamina"},
    "sustain": {"sustain"},
    "full": FULL,
    "full_h2h": FULL,
    **{"no_" + k: FULL - {k} for k in sorted(FULL - {"wet"})},
}


def write(name, header, rows):
    with (HERE / "results" / name).open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def estimate(horses, races, seed, **kwargs):
    return simulate(horses, races, 20000, seed, probabilities=True, **kwargs)


def scenarios(horses, sims=60000):
    """同じ乱数で馬場・ペース・直接対決だけを切り替える。"""
    races = direct_races()
    for going in (None, 0, 1, 2):
        for pace in (None, 0, 1, 2):
            for weight in (0, 0.5):
                win, _ = simulate(
                    horses,
                    races,
                    sims,
                    20261227,
                    going=going,
                    pace=pace,
                    h2h=weight,
                    probabilities=True,
                )
                yield [
                    "auto" if going is None else GOINGS[going],
                    "auto" if pace is None else PACES[pace],
                    weight,
                    horses[win.argmax()]["name"],
                    *win,
                ]


def main():
    results = []
    calibration = []
    for year in range(2010, 2026):
        rows = history(year)
        horses, races = inputs(rows)
        winner = [r["finish"] for r in rows].index("1")
        odds = np.array([float(r["odds"]) for r in rows])
        market = (1 / odds) / (1 / odds).sum()
        settings = (
            [(k, BETA, v) for k, v in CASES.items()]
            + [("full", b, FULL) for b in BETAS if b != BETA]
            + [("market", 0, None)]
        )
        for name, beta, parts in settings:
            if name == "market":
                win = market
                pace = [""] * 3
            else:
                win, pace = estimate(
                    horses,
                    races,
                    year,
                    components=parts,
                    beta=beta,
                    going=0,
                    h2h=0.5 if name == "full_h2h" else 0,
                )
            selected = win * odds > 1
            results.append(
                [
                    year,
                    name,
                    beta,
                    rows[winner]["name"],
                    rows[win.argmax()]["name"],
                    win[winner],
                    -np.log(win[winner]),
                    sum(win**2) + 1 - 2 * win[winner],
                    selected.sum(),
                    odds[winner] if selected[winner] else 0,
                    *pace,
                ]
            )
            if name == "full" and beta == BETA:
                for i, p in enumerate(win):
                    calibration.append((p, i == winner))
    write(
        "backtest.csv",
        [
            "year",
            "model",
            "beta",
            "winner",
            "first",
            "p_win",
            "log_loss",
            "brier",
            "stakes",
            "return",
            "slow",
            "normal",
            "fast",
        ],
        results,
    )
    summary = []
    for start, end in [
        (2010, 2025),
        (2010, 2014),
        (2015, 2025),
        (2015, 2018),
        (2019, 2025),
    ]:
        for name, beta, _ in settings:
            group = [
                r for r in results if start <= r[0] <= end and r[1:3] == [name, beta]
            ]
            stakes = sum(r[8] for r in group)
            summary.append(
                [
                    f"{start}-{end}",
                    name,
                    beta,
                    round(np.mean([r[6] for r in group]), 5),
                    round(np.mean([r[7] for r in group]), 5),
                    sum(r[3] == r[4] for r in group),
                    stakes,
                    round(sum(r[9] for r in group) / stakes, 4) if stakes else "",
                ]
            )
    write(
        "summary.csv",
        [
            "years",
            "model",
            "beta",
            "log_loss",
            "brier",
            "wins",
            "stakes",
            "return_ratio",
        ],
        summary,
    )
    bins = []
    for lo, hi in [(0, 0.03), (0.03, 0.05), (0.05, 0.10), (0.10, 1)]:
        group = [x for x in calibration if lo <= x[0] < hi]
        bins.append(
            [lo, hi, len(group), sum(x[0] for x in group), sum(x[1] for x in group)]
        )
    write(
        "calibration.csv",
        ["min", "max_exclusive", "horses", "expected_wins", "wins"],
        bins,
    )
    horses = field()
    write(
        "scenarios.csv",
        ["馬場", "ペース", "直接対決倍率", "首位", *[h["name"] for h in horses]],
        scenarios(horses),
    )
    sensitivity = []
    for pace in (None, 0, 1, 2):
        for beta in BETAS:
            win, _ = estimate(horses, [], 20261227, beta=beta, pace=pace)
            sensitivity.append(
                [
                    beta,
                    "auto" if pace is None else ["スロー", "平均", "ハイ"][pace],
                    *win,
                ]
            )
    write(
        "sensitivity.csv", ["beta", "pace", *[h["name"] for h in horses]], sensitivity
    )


if __name__ == "__main__":
    main()

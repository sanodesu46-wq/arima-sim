"""有馬記念の年別比較。各年の結果は評価時だけ使用。"""

import csv
import numpy as np
from predict import HERE, FORM, features, history, run, markets


def inputs(rows):
    horses = []
    for row in rows:
        horses.append(
            dict(
                no=int(row["no"]),
                rating=int(row["rating"] or 110),
                mare=int(row["mare"]),
                **features(row)
            )
        )
    races = []
    for k in FORM:
        pairs = sorted((int(r[k].split("/")[0]), i) for i, r in enumerate(rows) if r[k])
        races.append((0.7 if k == "takara" else 1, [i for _, i in pairs]))
    return horses, races


def main():
    models = [("rating", 0), ("fixed", 0.5), ("full", 0), ("full", 0.5), ("full", 1)]
    out = []
    for year in range(2015, 2026):
        rows = history(year)
        horses, races = inputs(rows)
        winner = [r["finish"] for r in rows].index("1")
        for model, weight in models:
            p, _ = run(horses, races, 100000, year, model=model, h2h=weight, going=0)
            win = markets(p)["単勝"]
            loss = -np.log(win[winner])
            brier = sum(win**2) + 1 - 2 * win[winner]
            out.append(
                [
                    year,
                    model,
                    weight,
                    rows[winner]["name"],
                    rows[win.argmax()]["name"],
                    round(win[winner], 6),
                    round(loss, 6),
                    round(brier, 6),
                ]
            )
    with (HERE / "results/backtest.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "年",
                "モデル",
                "直接対決倍率",
                "勝馬",
                "本命",
                "勝馬の予測勝率",
                "LogLoss",
                "Brier",
            ]
        )
        writer.writerows(out)
    for m, w in models:
        subset = [r for r in out if r[1:3] == [m, w]]
        print(
            m,
            w,
            sum(r[3] == r[4] for r in subset),
            np.mean([r[-2:] for r in subset], axis=0),
        )


if __name__ == "__main__":
    main()

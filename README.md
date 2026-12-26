# 有馬記念2026 シミュレーション

第71回有馬記念(2026年12月27日 中山芝2500m 16頭)を1万回抽選し、勝率を出します。**オッズは使っていません。**

予想は2026年12月26日時点の情報によるもので、実際の結果ではありません。

## 実行

```
pip install -r requirements.txt
python3 predict.py                  # 1万回
python3 predict.py --going 良        # 当日の馬場を指定
python3 predict.py --pace ハイ       # ペースを指定
```

## 結果(上位5頭)

| 馬番 | 馬名 | 勝率 | 3着内率 |
|--:|---|--:|--:|
| 2 | ダノンデサイル | 15.2% | 42% |
| 1 | クロワデュノール | 13.8% | 38% |
| 10 | マスカレードボール | 12.5% | 35% |
| 8 | メイショウタバル | 9.2% | 28% |
| 16 | ゴリアット | 8.2% | 25% |

全頭は `results/win_rates.csv` にあります。

## 計算の流れ

1. JRAプレレーティングを強さの土台にする(牝馬は斤量差で+4)
2. 出走馬どうしの直接対決10レースの着順で補正する
3. 1回ごとにペース・馬場・位置取り・包まれる不利を抽選する
4. 道悪、中山実績、騎手、追い切り、前走と年齢の補正を足す
5. 「その日の運」の乱数を足し、合計点の順に着順を決める

## データ

| ファイル | 内容 |
|---|---|
| `data/entries.json` | 枠順、騎手、脚質、レーティング、各補正値 |
| `data/head_to_head.json` | 直接対決の着順。order は今回の馬番 |

`pos_early` と `pos_corner4` は0が先頭、1が最後方です。`jockey_top3` は中山芝2500mの複勝率で、`null` はデータなしです。

## 限界

- 補正の重みとペース・馬場の確率は人が決めた値で、過去のレースで検証していません。
- レーティングと対戦成績は同じレースを元にしており、一部は二重評価です。
- レーティングは今年の最高値なので、レガレイラのような過去の実績は反映されにくくなっています。
- スティンガーグラスのレーティングは推定です。同馬とゴリアットの脚質は、ほぼ1走からの推定です。
- 騎手の複勝率は、出典によって集計期間が違います(2016年以降、または2023年以降)。
- 馬体重、パドック、血統は入れていません。

## 主な出典(ウェブ検索の要約で確認)

- [JRA プレレーティング](https://www.jra.go.jp/datafile/ranking/g1/2026/arima.html)
- [スポーツナビ 宝塚記念結果](https://sports.yahoo.co.jp/keiba/race/result/2609030411)、[天皇賞・秋結果](https://sports.yahoo.co.jp/keiba/race/result/2605041111)、[ジャパンカップ結果](https://sports.yahoo.co.jp/keiba/race/result/2605050812)、[菊花賞結果](https://sports.yahoo.co.jp/keiba/race/result/2608040911)、[京都大賞典結果](https://sports.yahoo.co.jp/keiba/race/result/2608040211)
- [騎手データ](https://dir.netkeiba.com/keibamatome/detail.html?no=5882)、[騎手一覧](https://m-jockey.co.jp/keiba-navi/jra/arimakinen-jockey/)
- [馬場情報](https://topics.smt.docomo.ne.jp/article/sponichi/sports/sponichi-spngoo-20261226-0073)、[道悪成績](https://keiba-times.com/arima-kinen-2026-doaku/)

# 有馬記念2026 シミュレーション

中山芝2500m、16頭。2026年12月26日時点の入力に基づく試算。オッズは買い目の比較だけに使います。

## 実行（Python 3.10以上）

```sh
pip install -r requirements.txt
python predict.py --save
python predict.py --going 稍重 --pace ハイ --ticket ワイド
python predict.py --ticket 3連単 --h2h 0
python backtest.py
python -m unittest
```

単勝・複勝は10万回、馬連・ワイドは50万回、3連単は100万回。指定券種と入力オッズのうち最大の回数を使います。--sims で上書き可能。--seed は既定20261227。2.5万回ずつ集計します。--save は results/win_rates.csv を上書きします。

## 標準設定の結果

|馬番|馬名|勝率|3着内率|
|---:|---|---:|---:|
|2|ダノンデサイル|14.77%|40.07%|
|1|クロワデュノール|12.59%|36.13%|
|10|マスカレードボール|11.51%|33.73%|
|8|メイショウタバル|10.39%|30.76%|
|16|ゴリアット|8.28%|25.29%|

全頭の勝率、連対率、3着内率、理論単勝オッズ（勝率の逆数）は [CSV](results/win_rates.csv) に掲載。標準のペース分布はスロー27.11%、平均42.56%、ハイ30.33%。

## モデルの仮定

- JRA年間最高レーティングに牝馬4点を加算。直接対決10戦をPlackett–Luce法で反映。評価の重複を抑えるため --h2h は既定0.5（0で無効、1で従来）。騎手・中山補正も従来の半分。重複は残ります。
- 同年の宝塚記念とJCの着順を頭数で標準化して距離適性、菊花賞をスタミナ、JCを近走成績の代理指標に使用。2角からの進出と4角以降の失速から持続力を推定。残り1000mの実測ラップではありません。欠測は中立。
- 発馬、馬番、逃げ脚質から先頭争いに加わる頭数を抽選してペースを決定。競り合い、外を回る距離ロス、位置取り、包まれる不利、道悪、消耗を加味しGumbel乱数で順位を決定。馬場の仮定は良30%、稍重60%、重10%。
- 当日の補正は任意。例として day.json に次のように馬番別に指定し、python predict.py --day day.json で実行。数値は例示用です。

```json
{"2":{"tight":0.2,"hill":0.3,"fatigue":0.1,"body":0,"paddock":0,"pedigree":0}}
```

各値は−1〜1。順に小回り、急坂、疲労、馬体重増減の評価（kgではなく適正体重との比較）、パドック、血統。疲労だけ正が不利。未入力は0。distance、stamina、sustain、recent で代理指標も上書き可能。これらの当日評価は未収集です。

## オッズ比較

次の架空例を odds.json として python predict.py --odds odds.json で実行。実際には購入時点の払戻倍率を使い、幅がある場合は下限を指定。馬連・ワイドは同じ組を一度だけ入力。

```json
{"単勝":{"2":8.0},"複勝":{"1":2.1},"馬連":{"1-2":14},"ワイド":{"1-2":5},"3連単":{"2-1-10":120}}
```

確率×倍率−1が正の候補を降順で表示。予測誤差や締切までのオッズ変動があり、利益は保証されません。実オッズを使った回収率は未検証です。

## 2015〜2025年の検証

各年10万回。勝馬の対数損失と全馬の二乗誤差の和（Brier）を年平均。どちらも小さいほど良好です。[年別結果](results/backtest.csv)

|モデル|直接対決倍率|Log loss|Brier|
|---|---:|---:|---:|
|rating 能力のみ|0|2.4146|0.8840|
|fixed 適性・近走・対戦補正|0.5|2.4150|0.8860|
|full 展開込み|0|2.3843|0.8790|
|full 展開込み|0.5|2.3852|0.8804|
|full 展開込み|1|2.3868|0.8818|

全設定で本命の勝利は11戦中1戦。直接対決なしが僅差で最小ですが、検証数が少なく倍率の優劣は判断できません。係数は手動設定です。

過去年は事前レーティング（欠測110）と同年の先行3競走だけで再構成。直接対決もこの3戦に限定。通過順があれば位置を平均し、なければ中団。逃げ指定・騎手・調教・中山適性・当日補正は省略、馬場は良固定。2026年版全体の精度を示すものではありません。取消を除き中止を含め、対象年の有馬の着順は採点だけに使用。

## データと出典

data/history.csv はJRA公式の年別資料から抽出。URLの2025を対象年に置換。takara、kikka、jc は着順/頭数/1〜4角順位（通過順未取得時は先頭2項目のみ）。finish は有馬の結果。2026年は空欄。スティンガーグラスの推定110を公表113に更新。

- [プレレーティング](https://www.jra.go.jp/datafile/ranking/g1/2025/arima.html) ・ [有馬記念](https://www.jra.go.jp/datafile/seiseki/g1/arima/result/arima2025.html)
- [宝塚記念](https://www.jra.go.jp/datafile/seiseki/g1/takara/result/takara2025.html) ・ [菊花賞](https://www.jra.go.jp/datafile/seiseki/g1/kikka/result/kikka2025.html) ・ [ジャパンC](https://www.jra.go.jp/datafile/seiseki/g1/jc/result/jc2025.html)

2026年は data/entries.json の位置取り（0が先頭、1が最後方）を優先。スティンガーグラスとゴリアットは脚質の資料が少なく、騎手の集計期間も混在。data/head_to_head.json の order は今回の馬番です。

## 主な出典(ウェブ検索の要約で確認)

- [JRA プレレーティング](https://www.jra.go.jp/datafile/ranking/g1/2026/arima.html)
- [スポーツナビ 宝塚記念結果](https://sports.yahoo.co.jp/keiba/race/result/2609030411)、[天皇賞・秋結果](https://sports.yahoo.co.jp/keiba/race/result/2605041111)、[ジャパンカップ結果](https://sports.yahoo.co.jp/keiba/race/result/2605050812)、[菊花賞結果](https://sports.yahoo.co.jp/keiba/race/result/2608040911)、[京都大賞典結果](https://sports.yahoo.co.jp/keiba/race/result/2608040211)
- [騎手データ](https://dir.netkeiba.com/keibamatome/detail.html?no=5882)、[騎手一覧](https://m-jockey.co.jp/keiba-navi/jra/arimakinen-jockey/)
- [馬場情報](https://topics.smt.docomo.ne.jp/article/sponichi/sports/sponichi-spngoo-20261226-0073)、[道悪成績](https://keiba-times.com/arima-kinen-2026-doaku/)

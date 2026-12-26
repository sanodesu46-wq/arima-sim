# 有馬記念2026 シミュレーション

中山芝2500m、16頭。2026年12月26日時点の入力に基づく試算。オッズは評価・比較専用です。**過去11年の単勝期待値プラス判定は113点中1点的中、回収率5.93%。購入推奨には使えません。**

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
|8|メイショウタバル|13.77%|38.99%|
|2|ダノンデサイル|13.46%|38.05%|
|10|マスカレードボール|13.34%|38.33%|
|1|クロワデュノール|11.84%|34.11%|
|16|ゴリアット|8.31%|25.23%|

[全頭](results/win_rates.csv) ・ [係数とペース別の勝率](results/sensitivity.csv)。上位3頭は僅差。スローでは8番が約17%、ハイでは2番が約17%です。感度分析は条件付き確率の平均なので着順抽選とは少しずれます。

## モデルの仮定

- 年間最高レーティングに牝馬4点を加算。--beta は既定0.16。直接対決は重複を抑えるため既定で無効。--h2h 0.5 または 1 で従来の10戦を反映できます。
- 同年の宝塚を距離、JCを近走の指標に分離。天皇賞・春と菊花賞の頭数補正済み成績を中立値に縮小しスタミナとします。レーティングとの重複は残ります。
- 6競走の2角→4角の進出、4角→ゴールの変動、前方維持を35%、45%、20%で合成。後退を重ねて引きません。通過順による代理指標で、実測ラップは未使用です。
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

入力順に確率、損益分岐確率、抽選の標準誤差、出現回数、期待収益率（確率×倍率−1）を表示。30回未満は期待収益率を非表示。標準誤差にはモデルの誤差を含みません。

## 検証

[年別](results/backtest.csv) ・ [期間別・補正別](results/summary.csv) ・ [予測確率帯と実勝数](results/calibration.csv)

各年2万通りの展開でGumbel乱数に対応する条件付き単勝確率を平均。下表は対数損失（小さいほど良好）。市場は最終単勝オッズの逆数を合計1に正規化。

|期間|能力のみ|新構成|市場|
|---|---:|---:|---:|
|2015〜2025|2.3721|2.3463|1.7233|
|2019〜2025|2.2728|2.2652|1.6299|

βは0.10、0.13、0.16、0.20、0.25、0.30を比較。2015〜2018年の対数損失が最小の0.16を暫定採用。全期間の結果も確認しており、独立した外部検証ではありません。旧版の平均2.3852とはデータと推定法も異なります。

fullから各補正を外した結果はno_で始まる行。full_h2hは過去6競走の対戦を0.5倍で追加。位置とペースには相互作用があります。11戦と少なく展開モデルの効果は未確認です。スタミナ単独の改善も確認できません。

各年の最終単勝オッズで期待収益率が正の全馬に1単位ずつ賭けた仮定。113単位に対して払戻6.7単位。前日や購入時点のオッズでの再現性、他券種の回収率は未検証。最終オッズと有馬の着順は予測入力から除外しています。

過去年は事前レーティング（欠測110）と下記6競走を使用。175頭中123頭の通過順を取得。序盤の平均位置が先頭から8%以内なら逃げ、欠損時は試行ごとに位置を一様抽選。騎手・調教・中山・当日補正なし、良固定。取消を除き中止を含みます。2026年は登録済み脚質・位置を使用するため検証条件とは差があります。

## データと出典

data/history.csv の先行6競走は着順/頭数/1〜4角順位。旧形式のコーナー隊列は括弧内を同順位として近似。finish は有馬の結果、odds は[netkeiba](https://db.netkeiba.com/race/202506050811/)の確定単勝倍率（年＋06050811、2015年は06050810、2016年は06050910）。2026年は両列空欄。JRAのURLは年を置換。

- [天皇賞・春](https://www.jra.go.jp/datafile/seiseki/g1/haruten/result/haruten2025.html) ・ [ダービー](https://www.jra.go.jp/datafile/seiseki/g1/derby/result/derby2025.html) ・ [秋華賞](https://www.jra.go.jp/datafile/seiseki/g1/shuka/result/shuka2025.html)
- [プレレーティング](https://www.jra.go.jp/datafile/ranking/g1/2025/arima.html) ・ [有馬記念](https://www.jra.go.jp/datafile/seiseki/g1/arima/result/arima2025.html)
- [宝塚記念](https://www.jra.go.jp/datafile/seiseki/g1/takara/result/takara2025.html) ・ [菊花賞](https://www.jra.go.jp/datafile/seiseki/g1/kikka/result/kikka2025.html) ・ [ジャパンC](https://www.jra.go.jp/datafile/seiseki/g1/jc/result/jc2025.html)

2026年は data/entries.json の位置取り（0が先頭、1が最後方）を優先。スティンガーグラスとゴリアットは脚質の資料が少なく、騎手の集計期間も混在。data/head_to_head.json の order は今回の馬番です。

## 主な出典(ウェブ検索の要約で確認)

- [JRA プレレーティング](https://www.jra.go.jp/datafile/ranking/g1/2026/arima.html)
- [スポーツナビ 宝塚記念結果](https://sports.yahoo.co.jp/keiba/race/result/2609030411)、[天皇賞・秋結果](https://sports.yahoo.co.jp/keiba/race/result/2605041111)、[ジャパンカップ結果](https://sports.yahoo.co.jp/keiba/race/result/2605050812)、[菊花賞結果](https://sports.yahoo.co.jp/keiba/race/result/2608040911)、[京都大賞典結果](https://sports.yahoo.co.jp/keiba/race/result/2608040211)
- [騎手データ](https://dir.netkeiba.com/keibamatome/detail.html?no=5882)、[騎手一覧](https://m-jockey.co.jp/keiba-navi/jra/arimakinen-jockey/)
- [馬場情報](https://topics.smt.docomo.ne.jp/article/sponichi/sports/sponichi-spngoo-20261226-0073)、[道悪成績](https://keiba-times.com/arima-kinen-2026-doaku/)

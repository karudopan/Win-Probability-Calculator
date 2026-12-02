# 解析スクリプト

作業時のファイル名のまま（カレントディレクトリにデータがある前提）で書かれている。
`data/validation/` での名前との対応：

| スクリプト内の名前 | data/validation/ |
|---|---|
| events.json | events_C1.json |
| events84.json | events_C2.json |
| eventsC3d.json / eventsC4d.json / eventsC5d.json | events_C3.json / events_C4.json / events_C5.json（重複除去済み） |
| eventsC5.json, orderC5.json（重複除去前） | 含めていない（c5analyze.py の入力。出力が events_C5.json） |

| スクリプト | 内容 |
|---|---|
| validate.py | C1〜C5 の勝率・決着ターンをシミュレーターで再現（モデルを変えたら必ず実行） |
| fitall.py | 命中・LUK回避・VIT防御・クリ率の係数の当てはめ（7条件） |
| critfit.py | クリダメージの式・倍率つきスキルのクリ指数の当てはめ |
| turnfit.py | 行動ゲージ（AGI指数・閾値）の当てはめ |
| c5analyze.py | C5 の集計（スキル別の命中・クリ・ダメージ・ヒット順・行動順・スキル遷移） |
| build_xlsx.py | 検証ブック（あるけみすと_戦闘検証.xlsx）の生成 |
| run2612.py / sens2612.py | 2026/12 大会の予想と感度分析 |

# あるけみすと 個人戦 勝率予想ツール（作業一式）

**最初に CLAUDE.md を読ませてください。** いまの状態・手順・守ること（ユーザー名を使わない等）がまとまっています。

## 通常の Claude で続きをするとき

1. この zip をチャットに添付し、「CLAUDE.md を読んで、続きから作業して」と頼む
2. 動画を検証に使うときは、動画と一緒に両者のステータス画面・スキル構成のスクショ、どちらが挑んだかを送る
3. 大会の予想は、出場者比較画面のスクショを送って「勝率を予測して」と頼む

## すぐ試す

```
python sim/alchemist_sim.py data/tournaments/2026-12b_実ステ.json --n 20000 --matrix   # 大会の予想
python tools/analysis/sens_tournament.py data/tournaments/2026-12b_実ステ.json         # 前提を変えた場合
python tools/analysis/validate.py                                                     # 動画 C1〜C5 の再現
python tools/analysis/check_collab.py                                                 # 共同作成者の模擬戦との比較
python tests/test_skills.py                                                           # 全120スキルの動作確認
```

シミュレーターは Python 3.9 以上の標準ライブラリだけで動く。動画の解析には ffmpeg・tesseract（jpn）・numpy・Pillow が必要。

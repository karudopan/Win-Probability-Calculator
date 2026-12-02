"""あるけみすと 個人戦 勝率シミュレーター（第7版・暫定モデル）

使い方:
    python alchemist_sim.py entrants.json [--n 20000] [--matrix] [--json out.json]
    entrants.json は出場者8人のリスト（番号順）。形式は data/tournaments/ のファイルを参照。

第7版の変更点（2026/12/02）
- スキルの値を 2026/8/15 調整後の wiki（共同作成者のスキル事典）に合わせて約30技を更新。動画で確かめた技は変更なし
- 砲撃士・賢者の10技を追加（全120技）。アルカシェルを実装
- 詳細と仮定は docs/09（第7版の節）

第6版の変更点（2026/12/02）
- wiki の全110スキルを実装（未実装だった70個を追加。wiki の値のまま・動画未検証）。仮定は docs/09 に一覧
- 状態異常（沈黙・鈍足・老化・閃光・ジャミング）、魔除けの祈り、クリガード、アイスシールド、ループストップ等の仕組みを追加
- 既存スキルの計算と乱数の使い方は変えていない（C1〜C5 の再現値・2大会の予想は第5版と完全に一致）

第5版の変更点（2026/12 個人戦の予想で追加）
- 100ターン経過時は番号が若い方（battle の f1）が負け（ユーザー確認）。PARAMS["timeout_rule"]
- ファイアボール・精神統一・バトルクライ・スピードブースト・射撃精度アップ・シャドウステップ・
  一騎当千・ラストスタンド・回復の風・シュートザダイスを追加（wiki の値のまま・動画未検証）
- 魔法スキルのランダムクリ（rand_crit）に対応、上位職の職業補正を追加、未実装スキルは警告して効果なし扱い

測定値（動画検証 C1〜C5、攻撃約16,300回）と wiki の値を組み合わせた暫定モデル。
不確かな前提は PARAMS にまとめてあり、検証が進んだら差し替える。

第4版の変更点（C5：スキルありの相手B戦で検証）
- ブレードジャグラーを追加：(STR×0.77×U(.66,1)+DEX×0.66)×(1−0.08×段)−VIT×U(.5,1)、3〜5回
- 魔法の命中係数 1.81（通常の1.5倍）、倍率つきスキルのクリ追加分の指数 0.32（117件）
- フォーミュラーゼロ（倍率1.6・物理と魔法の高い方・クリなし）、ステラ・フィナーレ（倍率1.9・回数）、
  追撃の矢（2.2×2）、疾風迅雷（2.0×2）の倍率と発動率がwikiどおりであることを確認
- スキルを使っても行動順は変わらない（スキルなしのC3と同じ割合）

第3版の変更点（C4：相手C戦で検証）
- LUK回避・VIT防御はAGI回避より先に（独立に）判定：2.35%×防御LUK/攻撃DEX、2.27%×防御VIT/攻撃DEX
- AGI回避を抜ける確率 = 1.21 × DEX/防御AGI（7条件で一致）、クリ時は 2.40
- クリ率 = 8.15% × (攻撃LUK/防御LUK)^0.84（LUK比 0.62〜1.62 の7条件）
- 行動ゲージ：AGI^0.6、満タン＝速い側の0.7倍、余りは持ち越し（AGI比 1.0〜2.03 の4条件）
- 倍率つきスキルのクリ追加分 = 攻撃ステ×2×倍率^0.36（疾風迅雷 16件のみ・暫定）

第2版（C3）で確定
- クリダメージ：攻撃値×(0.5〜1.0) + 攻撃値×2 − VIT×(0.325〜0.65)
"""
import math
import random
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 調整用パラメータ（検証で更新していく）
# ---------------------------------------------------------------------------
PARAMS = {
    # 判定順：クリ判定 → LUK回避 → VIT防御 → AGI回避（LUK/VITはAGIより先に判定する方が7条件でよく合う）
    # AGI回避を通過する確率 = k × 攻撃DEX/防御AGI（上限1）
    "hit_k": 1.21,        # 通常（物理7条件）
    "hit_k_crit": 2.40,   # クリティカル時（7条件）
    "hit_k_magic": 1.81,  # 魔法（3条件。通常の1.5倍＝wikiの「DEX×1.5」と一致）
    # LUK回避 = k × 防御LUK/攻撃DEX、VIT防御 = k × 防御VIT/攻撃DEX（物理のみ。7条件）
    "luk_evade_k": 0.0235, "vit_block_k": 0.0227, "minor_evade_cap": 0.30,
    # クリ率 = base × (攻撃LUK/防御LUK)^exp（LUK比 0.62〜1.62 の7条件）
    "crit_base": 0.0815, "crit_exp": 0.84, "crit_cap": 0.50, "crit_cap_judge": 1.00,
    # クリダメージ：攻撃値×U(crit_atk_lo,1) + 攻撃ステ×crit_bonus×倍率^crit_skill_exp − VIT×U(crit_def_lo, crit_def_hi)
    "crit_atk_lo": 0.5, "crit_def_lo": 0.325, "crit_def_hi": 0.65,
    "crit_bonus": 2.0,
    "crit_skill_exp": 0.32,   # 倍率つきスキルのクリ117件（疾風迅雷・追撃の矢・ステラ）。倍率1なら影響なし
    # 行動ゲージ：毎ティック AGI^agi_exp × U(0,1) を加算、速い側の gauge_k 倍で行動・余りは持ち越し
    "agi_exp": 0.6, "gauge_k": 0.7,
    # 呪縛のオーラ：相手の発動率 -5%
    "aura": 0.05,
    # 吟遊詩人の職業補正（発動率 +5%弱）
    "bard_bonus": 0.045,
    # 毒：毒状態のキャラが行動するたびに現在HPの20%
    "poison_rate": 0.20,
    "max_turns": 100,
    # 100ターン経過時：番号が若い方（battle の f1）が負け（ユーザー確認 2026/12）。"hp_ratio" で旧仕様
    "timeout_rule": "lower_loses",
    # 僧侶の職業補正：スキルMP -5（wiki・未検証）
    "priest_mp_cut": 5,
}

# ---------------------------------------------------------------------------
# スキル定義（wiki「職業とスキル」2025/05/26 調整後の値）
#   kind: phys / magic / buff / heal / special / passive
#   uses: 使用回数（個人戦では非公開のため仮定。バフは1回、他は99回）
# ---------------------------------------------------------------------------
SKILLS = {
    "勇猛果敢":   dict(kind="buff", rate=85, mp=5, buff={"STR": 1.35, "DEX": 1.15}, uses=1),
    "旅人の知恵": dict(kind="buff", rate=85, mp=8, buff={s: 1.16 for s in ("STR", "DEX", "AGI", "INT", "VIT", "LUK")}, uses=1),
    "豪運の持ち主": dict(kind="buff", rate=100, mp=10, buff={"LUK": 1.50, "STR": 1.05, "DEX": 1.05}, str_from="LUK", uses=1),
    "フォーミュラーゼロ": dict(kind="formula", rate=75, mp=18, mult=1.6, hits=3, crit=False),
    "狂鬼乱武":   dict(kind="phys", rate=70, mp=25, mult=0.75, hits=5, crit=True, crit_x=2.6, self_para=True),
    "破魔の一撃": dict(kind="magic", rate=85, mp=20, mp_int=True, mult=1.2, hits=1, sure_crit=True),
    "メテオストライク": dict(kind="magic", rate=60, mp=25, mp_int=True, mult=2.05, hits=(3, 5)),
    "ハーモニーの調べ": dict(kind="heal_cur", rate=80, mp=8, ratio=0.38),
    "氷の嘲笑":   dict(kind="magic", rate=90, mp=18, mult=1.7, hits=1),
    "パラリシスフォグ": dict(kind="magic", rate=85, mp=30, mult=2.0, hits=1, para=0.12, sleep=0.06),
    "疾風迅雷":   dict(kind="phys", rate=95, mp=7, mult=2.0, hits=2, crit=True, charge=True),  # 倍率2.0×2回はC4で確認
    "追撃の矢":   dict(kind="phys", rate=90, mp=10, mult=2.2, hits=2, crit=True, charge=False),
    "ソニックバレット": dict(kind="phys", rate=90, mp=10, mult=0.7, hits=1, crit=True, charge=True, extra_action=True, uses=3),
    "ステラ・フィナーレ": dict(kind="stella", rate=80, mp=22, mult=1.9, crit=True),  # 倍率1.9・回数=使用済み攻撃スキル種類数+1（C5で確認）
    "ブレードジャグラー": dict(kind="blade", rate=80, mp=18, mult=0.77, mult_dex=0.66, decay=0.08, hits=(3, 5), crit=True),  # C5で確認
    "マグナムハーモニクス": dict(kind="magnum", rate=80, mp=20, mult=1.75, mult_int=1.75, crit=True, charge=True),
    "チャージ":   dict(kind="charge", rate=90, mp=15),
    "神水スプラッシュ": dict(kind="regen", rate=80, mp=30, uses=1),
    "アースクエイク": dict(kind="magic", rate=80, mp=20, mp_int=True, mult=2.9, hits=1),
    "ミラージュチェイン": dict(kind="magic", rate=90, mp=16, mult=(2.1, 2.6), hits=2),
    "癒しの鎖":   dict(kind="heal_int", rate=75, mp=10, mult=1.65),
    "毒矢":       dict(kind="phys", rate=100, mp=10, mult=1.0, hits=1, crit=False, charge=True, poison=True),
    "マナトリプラー": dict(kind="manatri", rate=100, mp=8, uses=1),
    "破壊の歌":   dict(kind="song", rate=80, mp=12, ratio=0.25),
    # --- 第5版で追加（wiki の値・未検証）
    "ファイアボール": dict(kind="magic", rate=95, mp=10, mult=2.9, hits=1, rand_crit=True, crit_x=1.9),
    "精神統一":   dict(kind="buff", rate=80, mp=5, buff={"INT": 1.30, "DEX": 1.05}, uses=1),
    "バトルクライ": dict(kind="buff", rate=85, mp=8, buff={"STR": 1.35, "DEX": 1.15}, uses=1),
    "スピードブースト": dict(kind="buff", rate=100, mp=0, buff={"AGI": 1.30}, uses=1),
    "射撃精度アップ": dict(kind="buff", rate=80, mp=7, buff={"DEX": 1.5, "STR": 1.1, "LUK": 1.1}, str_from="DEX", uses=1),
    "シャドウステップ": dict(kind="evade", rate=90, mp=5, bonus=0.25, uses=1),
    "一騎当千":   dict(kind="rateup", rate=80, mp=12, bonus=0.30, uses=1),
    "ラストスタンド": dict(kind="laststand", rate=90, mp=10, uses=1),
    "回復の風":   dict(kind="heal_max", rate=80, mp=10, ratio=0.15),
    "シュートザダイス": dict(kind="dice", rate=77, mp=7),
    # --- 第6版で追加（wiki の値・すべて動画未検証）。uses は「自分にかける系・重ねがけできない妨害＝1回、攻撃・その他＝99回」と仮定
    # 吟遊詩人
    "旋律の波動": dict(kind="buff", rate=90, mp=10, buff={s: 1.10 for s in ("STR", "DEX", "AGI", "INT", "VIT", "LUK")}, uses=1),
    "睡眠のセレナーデ": dict(kind="status", rate=90, mp=10, status="sleep", prob=0.30),
    "リズムの舞": dict(kind="gauge", rate=90, mp=7, ratio=0.5),  # 相手の行動ゲージを満タン値の50%減らす（量は仮定）
    # 僧侶
    "神聖なる手": dict(kind="heal_int", rate=100, mp=15, mult=1.5, skip_if_full=True),
    "魔除けの祈り": dict(kind="ward", rate=100, mp=12, uses=1),
    # シーフ
    "ダブルスティール": dict(kind="steal", rate=85, mp=8, mult=1.0, hits=1, crit=True, charge=True),
    "暗闇の刺客": dict(kind="assassin", rate=85, mp=10, mult=4.5, success=1 / 3),
    "奇襲攻撃": dict(kind="ambush", rate=100, mp=12, mult=4.3, crit=True),
    # ウィザード
    "アイスシールド": dict(kind="iceshield", rate=85, mp=12, cut=0.35, uses=1),
    "ライトニングボルト": dict(kind="magic", rate=90, mp=15, mult=1.9, hits=1, rand_crit=True, para=0.40, para_on_miss=True),
    # ソルジャー
    "シールドバッシュ": dict(kind="phys", rate=80, mp=10, mult=1.2, hits=1, crit=True, self_buff={"VIT": 1.20, "LUK": 1.06}),
    "スピンアタック": dict(kind="phys", rate=80, mp=12, mult=2.5, hits=1, crit=False),
    # 遊び人
    "ねこだまし": dict(kind="swapmagic", rate=80, mp=18, mult=2.0, rand_crit=True),
    "フルハウス": dict(kind="fullhouse", rate=20, mp=85),
    # モンク
    "正拳突き":   dict(kind="phys", rate=90, mp=8, mult=2.4, hits=1, crit=True, charge=True),
    "ループストップ": dict(kind="loopstop"),
    "クリガード": dict(kind="critguard", rate=90, mp=12, uses=1),
    "かばう":     dict(kind="passive"),  # 1対1では効果なし
    # ドラグーン
    "竜騎士の守護": dict(kind="buff", rate=100, mp=0, buff={"VIT": 1.50, "INT": 1.05}, uses=1),  # 「次の行動が早い」は未反映
    "竜巻の舞":   dict(kind="phys", rate=85, mp=18, mult=1.5, hits=1, crit=False, para=0.30),
    "魔力共鳴":   dict(kind="manares", rate=70, mp=12, uses=1),
    "アクアレイド": dict(kind="magic", rate=90, mp=18, mult=1.2, hits=1, rand_crit=True, charge=True, slow=0.60),
    # ネクロマンサー
    "魂の収穫":   dict(kind="harvest", rate=90, mp=18, mult=1.0),
    "冥界の風刃": dict(kind="phys", rate=85, mp=16, mult=1.0, hits=1, crit=False),  # 撃破時STR+40%は1対1では無関係
    "アシッドレイン": dict(kind="magic", rate=90, mp=35, mult=1.1, hits=5, charge=True, debuffs={"INT": (0.02, 1.0)}),
    # ガンナー
    "スティンガーショット": dict(kind="phys", rate=85, mp=12, mult=(2.3, 1.7), hits=2, crit=True, charge=True, debuffs={"VIT": (0.05, 1.0)}),
    "ネバーギブアップ": dict(kind="nevergiveup", rate=90, mp=10, uses=1),
    "トリノトリガー": dict(kind="passive"),  # 効果は mp_cost / amp で処理
    # バーサーカー
    "バーサクフォース": dict(kind="berserk", rate=90, mp=15, buff={"STR": 1.4, "DEX": 1.4, "AGI": 1.4, "INT": 1.2, "VIT": 1.2, "LUK": 1.2}, uses=1),
    "狂気の咆哮": dict(kind="debuff", rate=85, mp=10, ratio=0.88, uses=1),
    "ファイナルデスブロウ": dict(kind="phys", rate=80, mp=30, mult=4.8, hits=1, crit=False, self_hp1=True),  # 8月調整で命中低下（量は不明・未反映）
    "アジリティミラー": dict(kind="agimirror", rate=90, mp=10, uses=1),
    # レイス
    "ネザーバインド": dict(kind="nether", rate=90, mp=20, uses=1),
    "フォーチュンシフト": dict(kind="passive"),  # 味方がいないので入れ替え相手が自分だけ → 効果なし
    "ファントムボディ": dict(kind="passive"),  # 効果は hit_check で処理
    # ドクター
    "リザレクトライン": dict(kind="laststand", rate=80, mp=30, uses=1),  # 1対1では自分に付与と仮定
    "デッドリードーズ": dict(kind="magic", rate=80, mp=25, mult=3.55, hits=1, rand_crit=True, low_hit=True),
    "アネシアフィールド": dict(kind="buff", rate=85, mp=30, buff={"VIT": 1.40}, uses=1),
    # 侍
    "鬼神返し":   dict(kind="counter", rate=90, mp=18, mult=1.8, crit=True, guard=0.20),
    "魂滅斬":     dict(kind="mpburn", rate=80, mp=18, ratio=0.1),
    "不滅堅陣":   dict(kind="fudo", rate=85, mp=24, max_cut=0.5, uses=1),
    "侍魂":       dict(kind="passive"),  # 1対1では効果なし
    # ピエロ
    "戯れのカルナバル": dict(kind="carnival", rate=90, mp=18),
    "鏡の迷宮":   dict(kind="mirror", rate=85, mp=25),
    "ジョーカーラプソディ": dict(kind="joker", rate=85, mp=24, mult=1.8, step=0.2, cont=0.55),
    # ダンサー
    "静寂のシンフォニー": dict(kind="status", rate=80, mp=20, status="silence", prob=0.35),
    "リプリーズワルツ": dict(kind="waltz", rate=85, mp=22, mult=1.5, mult_status=2.1, hits=3),
    "時空のタランテラ": dict(kind="status", rate=80, mp=25, status="aged", prob=1.0, uses=1),
    "ラブリートキシン": dict(kind="toxin", rate=100, mp=7, para=0.12, poison=0.05, uses=1),
    "絆":         dict(kind="passive"),  # ペットなし
    # テイマー
    "スターズオブユニティ": dict(kind="phys", rate=85, mp=25, mult=1.3, hits=1, crit=True, charge=True),  # ペット追撃なし
    "ソウルサモン": dict(kind="passive"),  # ペットなし
    "アストラルエイム": dict(kind="astral", rate=95, mp=12, uses=1),
    "マジックウェイブ": dict(kind="manawave", rate=90, mp=35, uses=1),
    "マナシェル": dict(kind="passive"),  # 効果は deal で処理
    # アークメイジ
    "セレスティンフロー": dict(kind="celestine", rate=90, mp=12, step=0.01, uses=1),
    "アビサルゲイズ": dict(kind="magic", rate=85, mp=15, mult=3.0, hits=1),
    "カタストロフレイム": dict(kind="catastro", rate=70, mp=22, mp_int=True, mult=1.5, mult_dex=0.45, hits=(3, 5)),
    "ジャミングスペル": dict(kind="status", rate=90, mp=18, status="jam", prob=1.0, uses=1),
    "セーフティシーケンス": dict(kind="passive"),  # 設定回数が見えないため効果なし扱い
    # ラッキースター
    "クロマチックドロー": dict(kind="chromatic", rate=85, mp=10, uses=1),
    "スターブリンク": dict(kind="status", rate=95, mp=8, status="flash", prob=1.0, uses=1),
    "ハイローラー": dict(kind="highroller", rate=85, mp=16, mult=1.4, mult_luk=0.8, crit=True, charge=True),
    "ラッキーセブンズ": dict(kind="passive"),  # 効果はシュートザダイスで処理
    # 忍者
    "朧蛇":       dict(kind="phys", rate=80, mp=12, mult=2.2, hits=1, crit=True, para=0.25),  # 1対1は「狙われにくい状態」でない前提で2.2
    "刺閃":       dict(kind="phys", rate=85, mp=20, mult=1.25, hits=1, sure_crit=True),
    "変わり身の術": dict(kind="decoy", rate=80, mp=12, cost=0.10, uses=1),  # 技表は15%、8月の変更履歴と本文は10%。「次の行動が早まる」は未反映
    "影縫い":     dict(kind="kagenui", rate=90, mp=20, uses=1),
    # --- 第7版で追加：砲撃士・賢者（共同作成者のスキル事典＝wiki 2026/8/15 調整後の値・未検証）
    # 砲撃士
    "ブレイクキャノン": dict(kind="phys", rate=85, mp=35, mult=0.8, hits=5, crit=False, charge=True,
                         debuffs={"STR": (0.02, 0.25), "VIT": (0.02, 0.25)}),
    "殲滅砲撃":   dict(kind="phys", rate=75, mp=22, mult=1.0, hits=1, crit=True, crit_x=1.7, charge=True),  # 8月の威力強化後の係数は不明
    "シュレッドファイア": dict(kind="phys", rate=75, mp=20, mult=2.9, hits=1, crit=False, charge=True),  # 撃破時の飛散は1対1では無関係
    "ヘルタイマー": dict(kind="timer", rate=80, mp=25, mult=2.0, per_turn=0.25),  # 旧式。8月の強化後の値は不明
    "ペイルドライブ": dict(kind="passive"),  # 状態異常を受けたら INT+5%（戦闘中1回と仮定）。apply_status で処理
    # 賢者
    "アイシクルスピア": dict(kind="magic", rate=95, mp=12, mult=2.6, hits=1, rand_crit=True, charge=True),
    "ダークジャベリン": dict(kind="magic", rate=90, mp=20, mult=2.4, hits=1, rand_crit=True, mark=True),
    "ブラッディアイズ": dict(kind="magic", rate=85, mp=18, mult=1.9, hits=1, drain=0.10),
    "ピュリファイ": dict(kind="purify", rate=90, mp=15),
    "アルカシェル": dict(kind="passive"),  # 最初の自分の行動まで被ダメ -15%、初回行動の与ダメ -10%。amp で処理
    # レンジャー（ペット関連：ペットが出ないので効果なし）
    "動物の語り手": dict(kind="passive"),
    "猛獣強化":   dict(kind="passive"),
    # 1v1 では効果なし / 常時効果
    "ジャイアントキラー": dict(kind="passive"),
    "呪縛のオーラ": dict(kind="passive"),
    "双竜の躍動": dict(kind="passive"),
    "サガブレイズ": dict(kind="passive"),
    "鷹の目":     dict(kind="passive"),
    "幸運の裁定者": dict(kind="passive"),
}
ATTACK_KINDS = {"phys", "magic", "formula", "stella", "magnum", "blade",
                "steal", "assassin", "ambush", "swapmagic", "harvest", "joker", "waltz", "catastro", "highroller"}
# ステラ・フィナーレの「種類数」に数えない攻撃（分類が「特殊」の技。事典）
SPECIAL_ATTACKS = {"ダブルスティール", "ねこだまし", "魂の収穫"}
NON_ACTIVE_KINDS = ("passive", "unknown", "loopstop")
# 第6版の未検証パラメータ（wiki の記述があいまいなもの）
PARAMS.update({
    # トリノトリガー：消費MP ×(a + b×n)、威力 ×(c + d×n)。n＝トリノトリガーの設定回数（見えないので0と仮定。事典）
    # 威力は技表では n=0 で1.05倍、本文の式では1.025倍（要照合）
    "trino_mp": (5.0, 0.5), "trino_pow": (1.025, 0.0006), "trino_n": 0,
    # ネバーギブアップ：HPの減り具合に応じて威力係数に最大 +1.0（乱数を掛ける前。事典。線形と仮定）
    "ngu_add": 1.0,
    # 状態異常の持続：沈黙2回分・麻痺1回分・睡眠は毎回50%で起きる・鈍足/老化/閃光/ジャミングは戦闘終了まで（仮定）
    "silence_turns": 2, "slow_factor": 0.5, "aged_heal": 0.6, "jam_rate": 0.15,
    "flash_miss": (0.20, 0.15),  # 閃光：物理20%・魔法15%で強制ミス（8月調整後の技表）
    "phantom_evade": 0.05,  # ファントムボディ：AGI回避を抜ける確率から5ポイント引く（上限を掛ける前。事典）
    "low_hit_k": 1.21,  # デッドリードーズ（命中低）は魔法の1.5倍補正なしと仮定
})

STATS = ("HP", "MP", "STR", "DEX", "AGI", "INT", "VIT", "LUK")

# 出場者（個人戦 比較ページ：戦力50000調整後・装備込み）
ENTRANTS = [
    dict(name="11月大会#1", job="旅人", HP=61032, MP=15864, STR=6433, DEX=5005, AGI=12264, INT=4773, VIT=4313, LUK=4298,
         skills=["勇猛果敢", "フォーミュラーゼロ", "呪縛のオーラ", "双竜の躍動", "アルカシェル"]),
    dict(name="11月大会#2", job="旅人", HP=49704, MP=1383, STR=7413, DEX=4801, AGI=16159, INT=4689, VIT=3201, LUK=7066,
         skills=["豪運の持ち主", "狂鬼乱武", "幸運の裁定者", "呪縛のオーラ", "双竜の躍動"]),
    dict(name="11月大会#3", job="レンジャー", HP=42928, MP=18420, STR=5786, DEX=6501, AGI=8830, INT=6493, VIT=6973, LUK=3907,
         skills=["破魔の一撃", "メテオストライク", "ハーモニーの調べ", "氷の嘲笑", "パラリシスフォグ"]),
    dict(name="11月大会#4", job="吟遊詩人", HP=86552, MP=6456, STR=11746, DEX=8511, AGI=12835, INT=1609, VIT=1602, LUK=722,
         skills=["双竜の躍動", "追撃の矢", "ソニックバレット", "ステラ・フィナーレ", "幸運の裁定者"]),
    dict(name="11月大会#5", job="旅人", HP=46712, MP=10989, STR=7284, DEX=6027, AGI=7880, INT=7813, VIT=2820, LUK=8670,
         skills=["旅人の知恵", "マグナムハーモニクス", "チャージ", "ジャイアントキラー", "幸運の裁定者"]),
    dict(name="11月大会#6", job="旅人", HP=73920, MP=9762, STR=1618, DEX=2614, AGI=6868, INT=8904, VIT=7720, LUK=9778,
         skills=["呪縛のオーラ", "幸運の裁定者", "神水スプラッシュ", "アースクエイク", "ミラージュチェイン"]),
    dict(name="11月大会#7", job="バーサーカー", HP=81296, MP=9960, STR=9761, DEX=8286, AGI=11231, INT=1393, VIT=3557, LUK=2287,
         skills=["呪縛のオーラ", "ジャイアントキラー", "追撃の矢", "ソニックバレット", "ステラ・フィナーレ"]),
    dict(name="11月大会#8", job="シーフ", HP=27160, MP=7011, STR=6280, DEX=3456, AGI=8922, INT=10391, VIT=7856, LUK=7361,
         skills=["癒しの鎖", "毒矢", "マナトリプラー", "破壊の歌", "豪運の持ち主"]),
]

# 職業補正（表示値に含まれていない前提。上位職は下位職と同じ）
# 賢者はウィザードと同じ INT+5%（ユーザー確認 2026/12/02）。砲撃士は不明（補正なし）
# 上位職 → 下位職：バーサーカー←ソルジャー、侍←モンク、ピエロ←遊び人、アークメイジ←ウィザード、忍者←シーフ、
#   ドクター←僧侶（MP-5）、ダンサー←吟遊詩人（発動率+）、レイス←ネクロマンサー、テイマー←レンジャー、ラッキースター←ドラグーン
JOB_BONUS = {"ソルジャー": {"STR": 1.05}, "バーサーカー": {"STR": 1.05}, "シーフ": {"AGI": 1.05}, "忍者": {"AGI": 1.05},
             "ウィザード": {"INT": 1.05}, "アークメイジ": {"INT": 1.05}, "賢者": {"INT": 1.05}, "モンク": {"VIT": 1.05}, "侍": {"VIT": 1.05},
             "遊び人": {"LUK": 1.05}, "ピエロ": {"LUK": 1.05}, "ガンナー": {"DEX": 1.05}}
BARD_JOBS = ("吟遊詩人", "ダンサー")
PRIEST_JOBS = ("僧侶", "ドクター")


@dataclass
class Fighter:
    name: str
    base: dict
    skills: list
    job: str
    hp: float = 0
    mp: float = 0
    mult: dict = field(default_factory=dict)
    uses: list = field(default_factory=list)
    ptr: int = 0
    gauge: float = 0.0
    charge: bool = False
    regen: bool = False
    poison: bool = False
    skip: int = 0
    sleep: bool = False
    mp_mult: float = 1.0
    attack_types: set = field(default_factory=set)
    evade_bonus: float = 0.0
    last_stand: bool = False
    no_skill: bool = False
    rate_bonus: float = 0.0
    # 第6版で追加した状態
    ward: int = 0             # 魔除けの祈り（状態異常を1回無効）
    silence: int = 0          # 沈黙（残り回数）
    slow: bool = False        # 鈍足（行動ゲージの増加量半減）
    aged: bool = False        # 老化（回復量 -40%）
    jam: bool = False         # ジャミングスペル（発動率 -15%）
    flash: bool = False       # 閃光（自分の攻撃が10%で強制ミス）
    critguard: bool = False   # クリガード
    ice: float = 0.0          # アイスシールド（魔法ダメージ軽減率）
    ngu: bool = False         # ネバーギブアップ
    fudo: bool = False        # 不滅堅陣
    toxin: bool = False       # ラブリートキシン
    astral: int = 0           # アストラルエイム
    manawave: bool = False    # マジックウェイブ
    celestine: bool = False   # セレスティンフロー
    decoy: int = 0            # 変わり身の術
    kagenui: bool = False     # 影縫い
    kage_ev: float = 0.0
    kage_dex: float = 0.0
    stance: bool = False      # 鬼神返しの構え
    stance_hits: int = 0
    roared: bool = False      # 狂気の咆哮を受けた（重複しない）
    nethered: bool = False    # ネザーバインドを受けた（重複しない）
    max_taken: float = 0.0    # 魂の収穫用：この戦闘で受けた最大ダメージ
    n_used: int = 0           # この戦闘で使ったスキルの回数（トリノトリガー）
    bturn: int = 0            # 現在の戦闘ターン（奇襲攻撃）
    gauge_T: float = 0.0      # 行動ゲージの満タン値（リズムの舞）
    did_attack: bool = False
    # 第7版で追加
    down: dict = field(default_factory=dict)  # 累積の能力低下（スティンガー・アシッドレイン・ブレイクキャノン）
    marks: int = 0            # ダークジャベリンの刻印
    acted: bool = False       # この戦闘で行動したか（アルカシェル）
    timer_turn: int = -1      # ヘルタイマーを設置したターン（-1 は未設置）
    paledrive: bool = False   # ペイルドライブ発動済み
    last_cost: float = 0.0    # 直前に払ったMP（魔力共鳴）

    def stat(self, s):
        v = self.base[s] * self.mult.get(s, 1.0)
        if self.kage_dex and s == "DEX":
            v *= 1 + self.kage_dex  # 影縫い
        if self.down:
            v *= 1 - self.down.get(s, 0.0)
        return v

    def has(self, sk):
        return sk in self.skills


_WARNED = set()


def make_fighter(e):
    for sk in e["skills"]:
        if sk not in SKILLS and sk not in _WARNED:
            _WARNED.add(sk)
            import sys
            print(f"[警告] 未実装スキル「{sk}」（{e['name']}）→ 効果なしとして計算", file=sys.stderr)
            SKILLS[sk] = dict(kind="unknown")
    base = {s: e[s] for s in STATS}
    for s, m in JOB_BONUS.get(e["job"], {}).items():
        base[s] *= m
    f = Fighter(e["name"], base, list(e["skills"]), e["job"])
    f.hp, f.mp = base["HP"], base["MP"]
    return f


def reset_battle(f):
    """戦闘ごとにリセットする状態（HP/MPは持ち越し）"""
    f.mult = {}
    f.uses = [SKILLS[s].get("uses", 99) for s in f.skills]
    f.ptr = 0
    f.gauge = 0.0
    f.charge = f.regen = f.poison = f.sleep = False
    f.skip = 0
    f.mp_mult = 1.0
    f.attack_types = set()
    f.evade_bonus = f.rate_bonus = 0.0
    f.last_stand = f.no_skill = False
    f.ward = f.silence = f.astral = f.decoy = f.stance_hits = f.n_used = f.bturn = 0
    f.slow = f.aged = f.jam = f.flash = f.critguard = f.ngu = f.fudo = f.toxin = False
    f.manawave = f.celestine = f.kagenui = f.stance = f.roared = f.nethered = f.did_attack = False
    f.ice = f.kage_ev = f.kage_dex = f.max_taken = f.gauge_T = f.last_cost = 0.0
    f.down = {}
    f.marks = 0
    f.acted = f.paledrive = False
    f.timer_turn = -1


def apply_status(d, status, P, ignore_ward=False):
    """状態異常を付与。魔除けの祈りがあれば1回無効化（フルハウスは無視）"""
    if d.ward and not ignore_ward:
        d.ward -= 1
        return
    if d.has("ペイルドライブ") and not d.paledrive:
        d.paledrive = True
        d.mult["INT"] = d.mult.get("INT", 1.0) * 1.05  # ペイルドライブ：状態異常を受けたら INT+5%（他の能力は不明）
    if status == "poison":
        d.poison = True
    elif status == "para":
        d.skip += 1
    elif status == "sleep":
        d.sleep = True
    elif status == "silence":
        d.silence = max(d.silence, P["silence_turns"])
    elif status == "slow":
        d.slow = True
    elif status == "aged":
        d.aged = True
    elif status == "jam":
        d.jam = True
    elif status == "flash":
        d.flash = True
    elif status == "manatri":
        d.mp_mult = 6.0


def has_status(f):
    return f.poison or f.skip > 0 or f.sleep or f.silence > 0 or f.slow or f.aged or f.jam or f.flash


def status_list(f):
    """解除できる状態異常の一覧（ピュリファイ）"""
    out = [n for n, on in (("poison", f.poison), ("para", f.skip > 0), ("sleep", f.sleep), ("silence", f.silence > 0),
                           ("slow", f.slow), ("aged", f.aged), ("jam", f.jam), ("flash", f.flash),
                           ("manatri", f.mp_mult > 1)) if on]
    return out


def clear_status(f, st):
    if st == "poison":
        f.poison = False
    elif st == "para":
        f.skip = 0
    elif st == "sleep":
        f.sleep = False
    elif st == "silence":
        f.silence = 0
    elif st in ("slow", "aged", "jam", "flash"):
        setattr(f, st, False)
    elif st == "manatri":
        f.mp_mult = 1.0


def heal(f, amount, P):
    if f.marks:
        f.marks -= 1  # ダークジャベリンの刻印：次の回復1回を無効化
        return
    if f.aged:
        amount *= P["aged_heal"]
    f.hp = min(f.base["HP"], f.hp + amount)


def amp(a, d, P, magic=False, skill=False, mult=1.0):
    """防御減算の前に掛かる倍率。何もなければ 1.0
    ネバーギブアップ・トリノトリガー・アルカシェル（攻撃側）／不滅堅陣・アイスシールド・鬼神返しの構え・アルカシェル（防御側）
    mult はその打の威力係数（ネバーギブアップの加算を倍率に直すのに使う）"""
    m = 1.0
    if a.ngu:
        m *= (mult + P["ngu_add"] * (1 - a.hp / a.base["HP"])) / mult
    if skill and a.has("トリノトリガー"):
        c, k = P["trino_pow"]
        m *= c + k * P["trino_n"]
    if not a.acted and a.has("アルカシェル"):
        m *= 0.90  # アルカシェル：初回行動の与ダメ -10%
    if d.fudo:
        m *= 1 - 0.5 * min(1.0, (1 - d.hp / d.base["HP"]) / 0.75)
    if magic and d.ice:
        m *= 1 - d.ice
    if d.stance:
        m *= 1 - SKILLS["鬼神返し"]["guard"]  # 鬼神返しの構え中は被ダメ -20%
    if not d.acted and d.has("アルカシェル"):
        m *= 0.85  # アルカシェル：最初の自分の行動まで被ダメ -15%
    return m


def sure_crit(d, rng):
    """確定クリ。クリガード中は10%（wiki）"""
    return rng.random() < 0.10 if d.critguard else True


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------
def crit_rate(a, d, P, x=1.0):
    r = (a.stat("LUK") / max(d.stat("LUK"), 1)) ** P["crit_exp"]
    cap = P["crit_cap_judge"] if a.has("幸運の裁定者") else P["crit_cap"]
    if d.critguard:
        return min(0.05, min(cap, P["crit_base"] * r * x) * 0.1)  # クリガード：90%減・最大5%（wiki）
    return min(cap, P["crit_base"] * r * x)


def hit_check(a, d, magic, crit, P, rng, skill=False, k_override=None):
    """True なら命中。変わり身 → 閃光 → 各種回避 → LUK回避 → VIT防御 → AGI回避 の順"""
    if d.decoy:
        d.decoy -= 1
        return False  # 変わり身の術：次の攻撃を1回無効化
    hit = _hit_core(a, d, magic, crit, P, rng, k_override)
    if not hit and skill and a.astral:
        a.astral -= 1  # アストラルエイム：外れる攻撃を1回だけ命中（通常攻撃では消費されない）
        return True
    if not hit and d.kagenui:
        d.kage_ev = min(0.40, d.kage_ev + 0.03)  # 影縫い：回避ごとに回避率+3%（最大40%）、DEX+2%（最大20%）
        d.kage_dex = min(0.20, d.kage_dex + 0.02)
    return hit


def _hit_core(a, d, magic, crit, P, rng, k_override=None):
    if a.flash and rng.random() < P["flash_miss"][1 if magic else 0]:
        return False  # 閃光（スターブリンク）：物理20%・魔法15%
    if d.evade_bonus and rng.random() < d.evade_bonus:
        return False  # シャドウステップ：能力差に関係なく25%で回避（事典）
    if d.kage_ev and rng.random() < d.kage_ev:
        return False  # 影縫い
    if not magic:
        if rng.random() < min(P["minor_evade_cap"], P["luk_evade_k"] * d.stat("LUK") / max(a.stat("DEX"), 1)):
            return False
        if rng.random() < min(P["minor_evade_cap"], P["vit_block_k"] * d.stat("VIT") / max(a.stat("DEX"), 1)):
            return False
    k = P["hit_k_crit"] if crit else (P["hit_k_magic"] if magic else P["hit_k"])
    if k_override is not None and not crit:
        k = k_override
    p_pass = k * a.stat("DEX") / max(d.stat("AGI"), 1)
    if d.has("ファントムボディ"):
        p_pass -= P["phantom_evade"]  # 上限を掛ける前に5ポイント引く
    return rng.random() < min(1.0, p_pass)


def floor_dmg(x, rng):
    return rng.randint(0, 2) if x <= 0 else int(x)


def phys_damage(atk_val, d, crit, P, rng, base=None):
    """atk_val = 攻撃ステ × 倍率。
    通常：atk×U(.66,1) − VIT×U(.5,1)
    クリ：atk×U(.5,1) + atk×2 − VIT×U(.325,.65)（C1〜C3 の5条件で一致）"""
    if not crit:
        return floor_dmg(atk_val * rng.uniform(0.66, 1.0) - d.stat("VIT") * rng.uniform(0.5, 1.0), rng)
    if base is None:
        base = atk_val
    mult = atk_val / base if base else 1.0
    bonus = base * P["crit_bonus"] * mult ** P["crit_skill_exp"]
    raw = atk_val * rng.uniform(P["crit_atk_lo"], 1.0) + bonus
    return floor_dmg(raw - d.stat("VIT") * rng.uniform(P["crit_def_lo"], P["crit_def_hi"]), rng)


def magic_damage(int_val, d, crit, P, rng, base=None):
    """通常：INT×倍率×U(.5,1) − (防御INT×U(.5,1) + 防御VIT×0.15)（メテオ・アースで一致）
    クリ（破魔の一撃など）：物理クリと同じ形と仮定（未検証）"""
    raw = int_val * rng.uniform(0.5, 1.0)
    dmul = 1.0
    if crit:
        b = base if base else int_val
        raw += b * P["crit_bonus"] * (int_val / b) ** P["crit_skill_exp"]
        dmul = P["crit_def_hi"]
    defense = (d.stat("INT") * rng.uniform(0.5, 1.0) + d.stat("VIT") * 0.15) * dmul
    return floor_dmg(raw - defense, rng)


def deal(d, dmg):
    if dmg > 0 and d.has("マナシェル") and d.mp > 0:
        shell = min(d.mp, dmg * 0.05)  # マナシェル：被ダメの5%をMPで肩代わり（wiki・未検証）
        d.mp -= shell
        dmg -= shell
    if dmg > d.max_taken:
        d.max_taken = dmg
    d.hp = max(0, d.hp - dmg)
    if d.hp <= 0 and d.last_stand:
        # ラストスタンド：1度だけ最大HPの1/3で復活、以降スキル使用不可・毒（wiki・未検証）
        d.last_stand = False
        d.hp = d.base["HP"] / 3
        d.no_skill = True
        d.poison = True


# ---------------------------------------------------------------------------
# 行動
# ---------------------------------------------------------------------------
def normal_attack(a, d, P, rng):
    a.did_attack = True
    hits = 2 if a.has("双竜の躍動") else 1
    for _ in range(hits):
        if d.hp <= 0:
            return
        crit = rng.random() < crit_rate(a, d, P)
        if hit_check(a, d, False, crit, P, rng):
            # サガブレイズ：通常攻撃がINT参照（C2で確認）／鷹の目：DEX参照（wiki、未検証）
            atk = a.stat("INT") if a.has("サガブレイズ") else (a.stat("DEX") * 0.9 if a.has("鷹の目") else a.stat("STR"))
            deal(d, phys_damage(atk * amp(a, d, P), d, crit, P, rng, atk))


def phys_hits(a, d, sk, n, P, rng, mults=None):
    for i in range(n):
        if d.hp <= 0:
            return
        m = mults[i] if mults else sk["mult"]
        if sk.get("charge") and a.charge and i == 0:
            m *= 2.7
            a.charge = False
        x = sk.get("crit_x", 1.0)
        if sk.get("sure_crit"):
            crit = sure_crit(d, rng)
        else:
            crit = sk.get("crit", True) and rng.random() < crit_rate(a, d, P, x)
        g = amp(a, d, P, skill=True, mult=m)
        if hit_check(a, d, False, crit, P, rng, skill=True):
            deal(d, phys_damage(a.stat("STR") * m * g, d, crit, P, rng, a.stat("STR") * g))
            if sk.get("poison"):
                apply_status(d, "poison", P)
            if sk.get("debuffs"):
                add_down(d, sk["debuffs"])
            if sk.get("para") and d.hp > 0 and rng.random() < sk["para"]:
                apply_status(d, "para", P)
        elif sk.get("poison"):
            apply_status(d, "poison", P)  # 付与判定は回避と無関係（wiki）


def add_down(d, debuffs):
    """当たるごとの能力低下を加算（上限つき）。例：スティンガーショット VIT -5%、ブレイクキャノン STR・VIT -2%（上限25%）"""
    for s, (per, cap) in debuffs.items():
        d.down[s] = min(cap, d.down.get(s, 0.0) + per)


_CARNIVAL_POOL = []


def carnival_pool():
    """戯れのカルナバルの候補：実装済みの使用型スキル（自身を除く）"""
    if not _CARNIVAL_POOL:
        _CARNIVAL_POOL.extend(sorted(n for n, s in SKILLS.items()
                                     if s["kind"] not in NON_ACTIVE_KINDS and s["kind"] != "carnival"))
    return _CARNIVAL_POOL


def magic_def(f, rng):
    return f.stat("INT") * rng.uniform(0.5, 1.0) + f.stat("VIT") * 0.15


def use_skill(a, d, name, P, rng):
    sk = SKILLS[name]
    k = sk["kind"]
    if k in ATTACK_KINDS:
        a.did_attack = True
    if k == "buff":
        for s, m in sk["buff"].items():
            a.mult[s] = a.mult.get(s, 1.0) * m
        src = sk.get("str_from")
        if src and a.stat(src) > a.stat("STR"):
            # 射撃精度アップ・豪運の持ち主：DEX（LUK）が STR を上回れば差の10%を STR に加える（事典）
            a.mult["STR"] = a.mult.get("STR", 1.0) * (1 + 0.1 * (a.stat(src) - a.stat("STR")) / max(a.stat("STR"), 1))
    elif k == "charge":
        a.charge = True
    elif k == "phys":
        hits = sk["hits"]
        mults = sk["mult"] if isinstance(sk["mult"], tuple) else None
        phys_hits(a, d, sk, hits, P, rng, mults)
        a.attack_types.add(name)
        if sk.get("self_para"):
            a.skip += 1
        for s, m in sk.get("self_buff", {}).items():
            a.mult[s] = a.mult.get(s, 1.0) * m  # シールドバッシュ（重ねがけ可）
        if sk.get("self_hp1") and a.hp > 1:
            a.hp = 1  # ファイナルデスブロウ：使用後HPが1
    elif k == "stella":
        n = len(a.attack_types) + 1  # 使った攻撃スキルの種類数＋1（初回は自身を含まない）
        a.attack_types.add(name)
        phys_hits(a, d, sk, n, P, rng)
    elif k == "blade":
        # (STR×0.77×U(.66,1) + DEX×0.66) × (1 − 0.08×段) − VIT×U(.5,1)、3〜5回（C5で確認）
        a.attack_types.add(name)
        for i in range(rng.randint(*sk["hits"])):
            if d.hp <= 0:
                break
            g = amp(a, d, P, skill=True)
            decay = 1 - sk["decay"] * i
            base_val = (a.stat("STR") * sk["mult"] + a.stat("DEX") * sk["mult_dex"]) * decay * g
            crit = rng.random() < crit_rate(a, d, P)
            if not hit_check(a, d, False, crit, P, rng, skill=True):
                continue
            if crit:
                deal(d, phys_damage(base_val, d, True, P, rng, a.stat("STR") * g))
            else:
                raw = (a.stat("STR") * sk["mult"] * rng.uniform(0.66, 1.0) + a.stat("DEX") * sk["mult_dex"]) * decay * g
                deal(d, floor_dmg(raw - d.stat("VIT") * rng.uniform(0.5, 1.0), rng))
    elif k == "magnum":
        a.attack_types.add(name)
        if d.hp > 0:
            m = sk["mult"]
            if a.charge:
                m *= 2.7
                a.charge = False
            g = amp(a, d, P, skill=True)
            crit = rng.random() < crit_rate(a, d, P)
            if hit_check(a, d, False, crit, P, rng, skill=True):
                p = phys_damage(a.stat("STR") * m * g, d, crit, P, rng, a.stat("STR") * g)
                q = a.stat("INT") * sk["mult_int"] * rng.uniform(0.5, 1.0) * g
                deal(d, p + int(q))
    elif k == "formula":
        a.attack_types.add(name)
        for i in range(sk["hits"]):
            if d.hp <= 0:
                break
            if not hit_check(a, d, True, False, P, rng, skill=True):
                continue
            gp, gm = amp(a, d, P, skill=True), amp(a, d, P, magic=True, skill=True)
            p = a.stat("STR") * sk["mult"] * rng.uniform(0.66, 1.0) * gp - d.stat("VIT") * rng.uniform(0.5, 1.0)
            q = a.stat("INT") * sk["mult"] * rng.uniform(0.5, 1.0) * gm - (d.stat("INT") * rng.uniform(0.5, 1.0) + d.stat("VIT") * 0.15)
            deal(d, floor_dmg(max(p, q), rng))
    elif k == "magic":
        a.attack_types.add(name)
        h = sk["hits"]
        n = rng.randint(*h) if isinstance(h, tuple) else h
        mults = sk["mult"] if isinstance(sk["mult"], tuple) else (sk["mult"],) * n
        vs_ice = name == "氷の嘲笑" and d.ice > 0  # 対アイスシールド：盾を解除して倍率2.5・クリあり（事典）
        if vs_ice:
            d.ice = 0.0
        for i in range(n):
            if d.hp <= 0:
                break
            m = 2.5 if vs_ice else mults[i]
            if sk.get("charge") and a.charge and i == 0:
                m *= 2.7
                a.charge = False
            if sk.get("sure_crit"):
                crit = sure_crit(d, rng)
            else:
                crit = bool((sk.get("rand_crit") or vs_ice) and rng.random() < crit_rate(a, d, P, sk.get("crit_x", 1.0)))
            if sk.get("mark"):
                d.marks += 1  # ダークジャベリン：外れても刻印を付ける
            if not hit_check(a, d, True, crit, P, rng, skill=True,
                             k_override=P["low_hit_k"] if sk.get("low_hit") else None):
                if sk.get("para_on_miss") and rng.random() < sk["para"]:
                    apply_status(d, "para", P)  # ライトニングボルト：回避されても麻痺判定
                continue
            g = amp(a, d, P, magic=True, skill=True, mult=m)
            hp_before = d.hp
            dmg = magic_damage(a.stat("INT") * m * g, d, crit, P, rng, a.stat("INT") * g)
            deal(d, dmg)
            if sk.get("drain"):
                heal(a, min(dmg, hp_before) * sk["drain"], P)  # ブラッディアイズ：与ダメの10%（相手の現在HPの10%が上限）
            if sk.get("para") and rng.random() < sk["para"]:
                apply_status(d, "para", P)
            elif sk.get("sleep") and rng.random() < sk["sleep"]:
                apply_status(d, "sleep", P)
            if sk.get("slow") and rng.random() < sk["slow"]:
                apply_status(d, "slow", P)
            if sk.get("debuffs"):
                add_down(d, sk["debuffs"])  # アシッドレイン：当たるごとに INT -2%
    elif k == "heal_cur":
        heal(a, a.hp * sk["ratio"], P)
    elif k == "heal_int":
        heal(a, a.stat("INT") * sk["mult"] * rng.uniform(0.5, 1.0), P)
    elif k == "regen":
        a.regen = True
    elif k == "heal_max":
        heal(a, a.base["HP"] * sk["ratio"], P)
    elif k == "evade":
        a.evade_bonus = sk["bonus"]
    elif k == "rateup":
        a.rate_bonus += sk["bonus"]
    elif k == "laststand":
        a.last_stand = True
    elif k == "dice":
        # サイコロ3個：100a+10b+c の固定ダメージ（物理の命中判定あり）。ゾロ目は 7777 確定命中（wiki・未検証）
        x, y, z = rng.randint(1, 6), rng.randint(1, 6), rng.randint(1, 6)
        if x == y == z:
            deal(d, int(d.hp * 0.77) if a.has("ラッキーセブンズ") else 7777)
        elif hit_check(a, d, False, False, P, rng, skill=True):
            deal(d, 100 * x + 10 * y + z)
    elif k == "manatri":
        apply_status(d, "manatri", P)
    elif k == "song":
        deal(d, int(d.hp * sk["ratio"]))
    # ---- 第6版（wiki の値・未検証）
    elif k == "status":
        if sk["prob"] >= 1 or rng.random() < sk["prob"]:
            apply_status(d, sk["status"], P)
    elif k == "debuff":
        if not d.roared:  # 狂気の咆哮：重複しない
            d.roared = True
            for s in ("STR", "DEX", "AGI", "INT", "VIT", "LUK"):
                d.mult[s] = d.mult.get(s, 1.0) * sk["ratio"]
    elif k == "gauge":
        d.gauge -= d.gauge_T * sk["ratio"]  # リズムの舞（ゲージはマイナスまで行く）
    elif k == "ward":
        a.ward = 1
    elif k == "steal":
        phys_hits(a, d, sk, 1, P, rng)
        ups = sorted((s for s, m in d.mult.items() if m > 1), key=lambda s: d.base[s] * (d.mult[s] - 1), reverse=True)
        for s in ups[:2]:
            a.mult[s] = d.mult.pop(s)  # 相手の上昇効果のうち実数の大きい2つを奪う（同じステは上書き）
    elif k == "assassin":
        a.attack_types.add(name)
        if rng.random() < sk["success"]:
            g = amp(a, d, P, skill=True)
            crit = sure_crit(d, rng)
            if hit_check(a, d, False, crit, P, rng, skill=True):
                deal(d, phys_damage(a.stat("STR") * sk["mult"] * g, d, crit, P, rng, a.stat("STR") * g))
        else:
            deal(d, rng.randint(0, 2))  # 失敗時は0〜2（事典）
    elif k == "ambush":
        a.attack_types.add(name)
        if a.bturn == 1:
            phys_hits(a, d, sk, 1, P, rng)
        else:
            deal(d, rng.randint(0, 2))
    elif k == "iceshield":
        a.ice = sk["cut"]
    elif k == "swapmagic":
        # ねこだまし：自分の魔法攻撃力と相手の魔法防御力を入れ替え（分類は特殊なのでステラの種類数に数えない）
        crit = rng.random() < crit_rate(a, d, P)
        if hit_check(a, d, True, crit, P, rng, skill=True):
            g = amp(a, d, P, magic=True, skill=True)
            raw = magic_def(d, rng) * sk["mult"] * g
            dfn = magic_def(a, rng)
            if crit:
                raw += d.stat("INT") * g * P["crit_bonus"] * sk["mult"] ** P["crit_skill_exp"]
                dfn *= P["crit_def_hi"]
            deal(d, floor_dmg(raw - dfn, rng))
    elif k == "fullhouse":
        for f in (d, a):
            for st in ("poison", "para", "sleep"):
                apply_status(f, st, P, ignore_ward=True)
    elif k == "critguard":
        a.critguard = True
    elif k == "manares":
        d.mp = a.mp + a.last_cost  # 使用者がこの技のMPを払う前の値にそろえる（事典）
    elif k == "harvest":
        if hit_check(a, d, True, False, P, rng, skill=True):
            if a.max_taken > 0:
                deal(d, int(a.max_taken))  # 受けた最大ダメージ（防御無視）
            else:
                deal(d, magic_damage(a.stat("INT") * sk["mult"] * amp(a, d, P, magic=True, skill=True), d, False, P, rng))
    elif k == "nevergiveup":
        a.ngu = True
    elif k == "berserk":
        for s, m in sk["buff"].items():
            a.mult[s] = a.mult.get(s, 1.0) * m
        a.no_skill = True  # 以後通常攻撃のみ
    elif k == "agimirror":
        a.mult["AGI"] = d.stat("AGI") / max(a.base["AGI"], 1)
    elif k == "nether":
        if not d.nethered:
            d.nethered = True
            d.uses = [max(0, u - 1) for u in d.uses]
    elif k == "counter":
        a.attack_types.add(name)
        a.stance, a.stance_hits = True, 0
    elif k == "mpburn":
        d.mp = max(0, d.mp - (a.mp + a.stat("INT")) * sk["ratio"])  # 使用者の（現在MP＋INT）×0.1（事典）
    elif k == "fudo":
        a.fudo = True
    elif k == "carnival":
        use_skill(a, d, rng.choice(carnival_pool()), P, rng)
    elif k == "mirror":
        # 状態異常・能力低下・チャージを写す。能力上昇とクリガード等は対象外（事典）
        for s, m in a.mult.items():
            if m < 1:
                d.mult[s] = m
        for s, v in a.down.items():
            d.down[s] = v
        if a.charge:
            d.charge = True
        for st, on in (("poison", a.poison), ("para", a.skip > 0), ("sleep", a.sleep), ("silence", a.silence > 0),
                       ("slow", a.slow), ("aged", a.aged), ("jam", a.jam), ("flash", a.flash)):
            if on:
                apply_status(d, st, P)
    elif k == "joker":
        a.attack_types.add(name)
        # 初段 INT×1.8、55%で連撃が続き、続くごとに係数 +0.2（事典）
        n = 1
        while n < 20 and rng.random() < sk["cont"]:
            n += 1
        for i in range(n):
            if d.hp <= 0:
                break
            if hit_check(a, d, True, False, P, rng, skill=True):
                m = sk["mult"] + sk["step"] * i
                g = amp(a, d, P, magic=True, skill=True, mult=m)
                deal(d, magic_damage(a.stat("INT") * m * g, d, False, P, rng))
    elif k == "waltz":
        a.attack_types.add(name)
        m = sk["mult_status"] if has_status(d) else sk["mult"]
        for _ in range(sk["hits"]):
            if d.hp <= 0:
                break
            if not hit_check(a, d, False, False, P, rng, skill=True):
                continue
            gp, gm = amp(a, d, P, skill=True), amp(a, d, P, magic=True, skill=True)
            p = a.stat("STR") * m * rng.uniform(0.66, 1.0) * gp - d.stat("VIT") * rng.uniform(0.5, 1.0)
            q = a.stat("INT") * m * rng.uniform(0.5, 1.0) * gm - magic_def(d, rng)
            deal(d, floor_dmg(max(p, q), rng))
    elif k == "toxin":
        a.toxin = True
    elif k == "astral":
        a.astral = 1
    elif k == "manawave":
        a.manawave = True
    elif k == "celestine":
        a.celestine = True
    elif k == "catastro":
        a.attack_types.add(name)
        for _ in range(rng.randint(*sk["hits"])):
            if d.hp <= 0:
                break
            if hit_check(a, d, True, False, P, rng, skill=True):
                g = amp(a, d, P, magic=True, skill=True)
                raw = (a.stat("INT") * sk["mult"] * rng.uniform(0.5, 1.0) + a.stat("DEX") * sk["mult_dex"]) * g
                deal(d, floor_dmg(raw - magic_def(d, rng), rng))
    elif k == "chromatic":
        c = rng.randint(0, 3)
        if c == 0:
            a.mult["STR"] = a.mult.get("STR", 1.0) * 1.4
            a.mult["DEX"] = a.mult.get("DEX", 1.0) * 1.05
        elif c == 1:
            a.mult["INT"] = a.mult.get("INT", 1.0) * 1.4
            a.mult["DEX"] = a.mult.get("DEX", 1.0) * 1.05
        elif c == 2:
            heal(a, a.base["HP"] * 0.2, P)
        else:
            apply_status(d, "para", P)
    elif k == "highroller":
        a.attack_types.add(name)
        chm = 1.0
        if a.charge:
            chm, a.charge = 2.7, False
        g = amp(a, d, P, skill=True) * chm
        crit = rng.random() < crit_rate(a, d, P)
        if hit_check(a, d, False, crit, P, rng, skill=True):
            if crit:
                base_val = (a.stat("STR") * sk["mult"] + a.stat("LUK") * sk["mult_luk"]) * g
                deal(d, phys_damage(base_val, d, True, P, rng, a.stat("STR") * g))
            else:
                raw = (a.stat("STR") * sk["mult"] * rng.uniform(0.66, 1.0) + a.stat("LUK") * sk["mult_luk"]) * g
                deal(d, floor_dmg(raw - d.stat("VIT") * rng.uniform(0.5, 1.0), rng))
    elif k == "decoy":
        a.hp -= a.hp * sk["cost"]
        a.decoy = 1
    elif k == "kagenui":
        a.kagenui = True
    # ---- 第7版（砲撃士・賢者）
    elif k == "timer":
        # ヘルタイマー：1回目は設置、2回目で INT×(2.0＋0.25×経過ターン) の魔法（旧式・8月強化後は不明）
        if a.timer_turn < 0:
            a.timer_turn = a.bturn
        else:
            a.did_attack = True
            a.attack_types.add(name)
            m = sk["mult"] + sk["per_turn"] * (a.bturn - a.timer_turn)
            a.timer_turn = -1
            crit = rng.random() < crit_rate(a, d, P)
            if hit_check(a, d, True, crit, P, rng, skill=True):
                g = amp(a, d, P, magic=True, skill=True, mult=m)
                deal(d, magic_damage(a.stat("INT") * m * g, d, crit, P, rng, a.stat("INT") * g))
    elif k == "purify":
        st = status_list(a)
        if st:
            clear_status(a, rng.choice(st))  # 状態異常を無作為に1つ解除
    return True


def do_counter(a, d, P, rng):
    """鬼神返し：構え中に受けた攻撃回数＋1回、STR×1.8 で反撃（wiki・未検証）"""
    sk = SKILLS["鬼神返し"]
    n = a.stance_hits + 1
    a.stance, a.stance_hits = False, 0
    a.did_attack = True
    for _ in range(n):
        if d.hp <= 0:
            return
        g = amp(a, d, P, skill=True, mult=sk["mult"])
        crit = rng.random() < crit_rate(a, d, P)
        if hit_check(a, d, False, crit, P, rng, skill=True):
            deal(d, phys_damage(a.stat("STR") * sk["mult"] * g, d, crit, P, rng, a.stat("STR") * g))


def mp_cost(a, name):
    sk = SKILLS[name]
    c = sk.get("mp", 0)
    if sk.get("mp_int"):
        c += a.stat("INT") / 50
    if a.job in PRIEST_JOBS:
        c = max(0, c - PARAMS["priest_mp_cut"])
    if a.has("トリノトリガー"):
        x, y = PARAMS["trino_mp"]
        c *= x + y * PARAMS["trino_n"]
    return c * a.mp_mult


def _is_active(a, j):
    sk = SKILLS[a.skills[j]]
    if sk["kind"] in NON_ACTIVE_KINDS or a.uses[j] <= 0:
        return False
    if sk.get("skip_if_full") and a.hp >= a.base["HP"]:
        return False  # 神聖なる手：HP満タンなら次の枠へ
    if sk["kind"] == "purify" and not status_list(a):
        return False  # ピュリファイ：解除する状態異常がなければ次の枠へ
    return True


def act(a, d, P, rng):
    """1行動。戻り値 True なら同じキャラがもう一度行動（ソニックバレット）"""
    a.did_attack = False
    hp0 = d.hp
    again = _act(a, d, P, rng)
    a.acted = True
    if a.did_attack:
        if d.stance:
            d.stance_hits += 1  # 鬼神返し：構え中に攻撃を受けた回数（回避も数える）
        if d.toxin and d.hp < hp0 and a.hp > 0:
            # ラブリートキシン：被弾時に攻撃者を麻痺12%・毒5%（wiki・未検証）
            if rng.random() < SKILLS["ラブリートキシン"]["para"]:
                apply_status(a, "para", P)
            if rng.random() < SKILLS["ラブリートキシン"]["poison"]:
                apply_status(a, "poison", P)
    return again


def _act(a, d, P, rng):
    if a.skip > 0:
        a.skip -= 1
        return False
    if a.sleep:
        if rng.random() < 0.5:
            a.sleep = False
        return False
    if a.regen:
        heal(a, a.base["HP"] * 0.05, P)
    if a.manawave:
        a.mp = min(a.base["MP"], a.mp + rng.randint(7, 12))
    if a.celestine:
        a.mult["INT"] = a.mult.get("INT", 1.0) * (1 + SKILLS["セレスティンフロー"]["step"])
    if a.poison:
        deal(a, int(a.hp * P["poison_rate"]))
        if a.hp <= 0:
            return False
    if a.stance:
        do_counter(a, d, P, rng)
        return False
    if a.silence > 0:
        a.silence -= 1
        normal_attack(a, d, P, rng)
        return False
    # 次に使うスキル（パッシブ・不明・使用回数切れは飛ばす。ループストップより後ろは前を使い切るまで使わない）
    n = len(a.skills)
    name = None
    for _ in range(2 * n):
        idx = a.ptr % n
        cand = a.skills[idx]
        if SKILLS[cand]["kind"] == "loopstop" and any(_is_active(a, j) for j in range(idx)):
            a.ptr = 0
            continue
        if _is_active(a, idx):
            name = cand
            break
        a.ptr += 1
    if name is None or a.no_skill:
        normal_attack(a, d, P, rng)
        return False
    sk = SKILLS[name]
    if sk["kind"] == "heal_max" and a.hp >= a.base["HP"]:
        normal_attack(a, d, P, rng)  # HP満タンなら回復せず通常攻撃（スキルは次回に持ち越し・仮定）
        return False
    rate = sk["rate"] / 100 + a.rate_bonus
    if a.job in BARD_JOBS:
        rate += P["bard_bonus"]
    if d.has("呪縛のオーラ"):
        rate -= P["aura"]
    if a.jam:
        rate -= P["jam_rate"]
    cost = mp_cost(a, name)
    if a.mp < cost or rng.random() >= rate:
        normal_attack(a, d, P, rng)  # 不発・MP不足 → 通常攻撃、次も同じスキルを試行
        return False
    a.mp -= cost
    a.last_cost = cost
    a.uses[a.ptr % n] -= 1
    a.ptr += 1
    a.n_used += 1
    use_skill(a, d, name, P, rng)
    return bool(sk.get("extra_action"))


def battle(f1, f2, P, rng):
    """1戦。勝者を返す（HP/MPは呼び出し側で持ち越し）"""
    for f in (f1, f2):
        reset_battle(f)
    fs = [f1, f2]
    turns = 0
    while turns < P["max_turns"]:
        # 行動ゲージ（鈍足は増加量を半分に。満タン値は鈍足前の速さで決める）
        raw = [f.stat("AGI") ** P["agi_exp"] for f in fs]
        T = max(raw) * P["gauge_k"]
        speeds = [s * P["slow_factor"] if f.slow else s for s, f in zip(raw, fs)]
        for f in fs:
            f.gauge_T = T
        while True:
            for i, f in enumerate(fs):
                f.gauge += speeds[i] * rng.random()
            ready = [i for i, f in enumerate(fs) if f.gauge >= T]
            if ready:
                i = max(ready, key=lambda j: fs[j].gauge)
                fs[i].gauge -= T
                break
        a, d = fs[i], fs[1 - i]
        again = True
        while again and turns < P["max_turns"]:
            turns += 1
            a.bturn = turns
            again = act(a, d, P, rng)
            if d.hp <= 0 or a.hp <= 0:
                break
        if d.hp <= 0:
            return a
        if a.hp <= 0:
            return d
    if P.get("timeout_rule") == "lower_loses":
        return f2  # f1 は常にトーナメント番号が若い側
    r1, r2 = f1.hp / f1.base["HP"], f2.hp / f2.base["HP"]
    if r1 == r2:
        return f1 if rng.random() < 0.5 else f2
    return f1 if r1 > r2 else f2


# 2026/12 個人戦（実ステータス・個人戦用装備込み。戦力調整なし）
ENTRANTS_2612 = [
    dict(name="12月大会#1", job="旅人", HP=1184, MP=690, STR=246, DEX=260, AGI=182, INT=283, VIT=417, LUK=176,
         skills=["メテオストライク", "ファイアボール"]),
    dict(name="12月大会#2", job="旅人", HP=448, MP=204, STR=180, DEX=151, AGI=88, INT=155, VIT=208, LUK=158,
         skills=["旅人の知恵", "疾風迅雷"]),
    dict(name="12月大会#3", job="遊び人", HP=568, MP=333, STR=117, DEX=228, AGI=285, INT=343, VIT=260, LUK=138,
         skills=["豪運の持ち主", "ブレードジャグラー", "精神統一", "シュートザダイス", "回復の風"]),
    dict(name="12月大会#4", job="シーフ", HP=544, MP=510, STR=212, DEX=201, AGI=163, INT=80, VIT=78, LUK=30,
         skills=["バトルクライ", "シャドウステップ", "スピードブースト", "射撃精度アップ", "ラストスタンド"]),
    dict(name="12月大会#5", job="ウィザード", HP=584, MP=132, STR=78, DEX=151, AGI=189, INT=400, VIT=192, LUK=115,
         skills=["豪運の持ち主", "メテオストライク"]),
    dict(name="12月大会#6", job="旅人", HP=1064, MP=294, STR=63, DEX=116, AGI=111, INT=107, VIT=191, LUK=102,
         skills=["一騎当千", "疾風迅雷", "回復の風", "疾風迅雷", "勇猛果敢"]),
    dict(name="12月大会#7", job="僧侶", HP=72, MP=99, STR=182, DEX=125, AGI=205, INT=213, VIT=172, LUK=145,
         skills=["疾風迅雷", "疾風迅雷"]),
    dict(name="12月大会#8", job="ドラグーン", HP=928, MP=228, STR=126, DEX=163, AGI=258, INT=156, VIT=115, LUK=79,
         skills=["双竜の躍動", "勇猛果敢", "神水スプラッシュ"]),
]


def tournament(P, rng, entrants=ENTRANTS):
    fs = [make_fighter(e) for e in entrants]
    qf = [battle(fs[0], fs[1], P, rng), battle(fs[2], fs[3], P, rng),
          battle(fs[4], fs[5], P, rng), battle(fs[6], fs[7], P, rng)]
    sf = [battle(qf[0], qf[1], P, rng), battle(qf[2], qf[3], P, rng)]
    champ = battle(sf[0], sf[1], P, rng)
    return [f.name for f in qf], [f.name for f in sf], champ.name


def head_to_head(e1, e2, P, rng, n=2000):
    w = 0
    for _ in range(n):
        a, b = make_fighter(e1), make_fighter(e2)
        if battle(a, b, P, rng) is a:
            w += 1
    return w / n


def predict(entrants, n=20000, seed=7, P=None):
    """大会を n 回シミュレーションし、各出場者の 1回戦突破・決勝進出・優勝 の確率を返す"""
    import collections
    P = P or PARAMS
    rng = random.Random(seed)
    qf_c, sf_c, ch_c = collections.Counter(), collections.Counter(), collections.Counter()
    for _ in range(n):
        q, s, c = tournament(P, rng, entrants=entrants)
        qf_c.update(q)
        sf_c.update(s)
        ch_c[c] += 1
    return [dict(no=i + 1, name=e["name"], qf=qf_c[e["name"]] / n, sf=sf_c[e["name"]] / n, win=ch_c[e["name"]] / n)
            for i, e in enumerate(entrants)]


def matrix(entrants, n=1000, seed=3, P=None):
    """全快同士の1対1勝率（行が番号の若い側＝時間切れで負ける側）"""
    P = P or PARAMS
    rng = random.Random(seed)
    m = len(entrants)
    M = [[None] * m for _ in range(m)]
    for i in range(m):
        for j in range(i + 1, m):
            w = head_to_head(entrants[i], entrants[j], P, rng, n)
            M[i][j], M[j][i] = w, 1 - w
    return M


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser(description="あるけみすと 個人戦 勝率予想")
    ap.add_argument("entrants", nargs="?", help="出場者8人のJSON（番号順）。省略時は ENTRANTS_2612")
    ap.add_argument("--n", type=int, default=20000, help="大会シミュレーション回数")
    ap.add_argument("--matrix", action="store_true", help="1対1の勝率表も出す")
    ap.add_argument("--json", help="結果をJSONで保存")
    args = ap.parse_args()
    ents = json.load(open(args.entrants, encoding="utf-8")) if args.entrants else ENTRANTS_2612
    if isinstance(ents, dict):
        ents = ents["entrants"]
    res = predict(ents, args.n)
    print(f"{'#':>2} {'名前':<12}{'1回戦突破':>9}{'決勝進出':>9}{'優勝':>8}")
    for r in res:
        print(f"{r['no']:>2} {r['name']:<12}{r['qf']:>9.1%}{r['sf']:>9.1%}{r['win']:>8.1%}")
    out = dict(result=res)
    if args.matrix:
        M = matrix(ents)
        print("\n1対1（全快、行が番号の若い側）")
        for i, e in enumerate(ents):
            print(f"{e['name']:<12}" + "".join("   -  " if v is None else f"{v:6.0%}" for v in M[i]))
        out["matrix"] = M
    if args.json:
        json.dump(out, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

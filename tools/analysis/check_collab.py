"""共同作成者の模擬戦データ（2026/12/01〜02、data/validation/collab_2026-12/）とモデルの予測を比べる

    python tools/analysis/check_collab.py
"""
import os
import sys, random, statistics
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'sim')); import alchemist_sim as S
P = S.PARAMS
B1 = dict(name="相手B(12/01)", job="旅人", HP=78112, MP=9938, STR=9079, DEX=6595, AGI=10012, INT=2785, VIT=4017, LUK=4438, skills=[])
D = dict(name="相手D", job="旅人", HP=70800, MP=5526, STR=12375, DEX=4142, AGI=10390, INT=4601, VIT=2352, LUK=5445,
         skills=["勇猛果敢", "スピンアタック", "ソニックバレット", "ステラ・フィナーレ", "双竜の躍動"])
E = dict(name="相手E", job="ラッキースター", HP=46248, MP=17598, STR=7768, DEX=8137, AGI=10055, INT=2874, VIT=4952, LUK=4563,
         skills=["狂気の咆哮", "旅人の知恵", "バーサクフォース", "ファントムボディ", "双竜の躍動"])
def run(a, b, n=4000, seed=1):
    rng = random.Random(seed); w = first = 0; T = []; orig = S.act
    for _ in range(n):
        x, y = S.make_fighter(a), S.make_fighter(b); log = []
        def act2(p, q, PP, r): log.append(p is x); return orig(p, q, PP, r)
        S.act = act2; win = S.battle(x, y, P, rng); S.act = orig
        w += win is x; first += log[0]; T.append(len(log))
    return w / n, first / n, statistics.median(T)
for lab, a, b, obs in (("スキルなし vs 相手D", B1, D, "4/178=2.2%  先手81/178=45.5%  中央値9"),
                       ("疾風迅雷 vs 相手D", dict(B1, skills=["疾風迅雷"]), D, "61/93=65.6%  先手44/93=47.3%  中央値7"),
                       ("疾風迅雷 vs 相手E", dict(B1, skills=["疾風迅雷"]), E, "54/90=60.0%  先手49/90=54.4%  中央値9")):
    w, f, m = run(a, b)
    print(f"{lab}: 予測 勝率{w:.1%} 先手{f:.1%} 中央値{m:.0f} ／ 実測 {obs}")
# 12/02 first hit vs 相手D : attacker = 相手B C3 stats
A = dict(STR=14431, DEX=3295, AGI=13919, INT=3622, VIT=1283, LUK=2569)
d = D
luk = min(.3, .0235 * d["LUK"] / A["DEX"]); vit = min(.3, .0227 * d["VIT"] / A["DEX"])
pn = min(1, 1.21 * A["DEX"] / d["AGI"]); pc = min(1, 2.40 * A["DEX"] / d["AGI"]); pm = min(1, 1.81 * A["DEX"] / d["AGI"])
cr = min(.5, .0815 * (A["LUK"] / d["LUK"]) ** .84)
ph = (1 - luk) * (1 - vit)
print(f"LUK回避{luk:.1%} VIT防御{vit:.1%} 通常抜け{pn:.1%} クリ抜け{pc:.1%} 魔法抜け{pm:.1%} クリ率{cr:.1%}")
print(f"スピン(クリなし) 予測{ph*pn:.1%} 実測13/39=33.3%")
print(f"ミラージュ(魔法) 予測{pm:.1%} 実測 1打目16/30=53.3% 2打目15/30=50.0%")
print(f"刺閃(確定クリ) 予測{ph*pc:.1%} 実測36/50=72.0%")
print(f"破魔(確定クリ魔法・今のモデル=k2.40) 予測{pc:.1%}、k=2.40×1.5なら{min(1,3.6*A['DEX']/d['AGI']):.1%} 実測35/35=100%")
print(f"疾風迅雷 予測{ph*((1-cr)*pn+cr*pc):.1%} 実測 1打目20/65=30.8% 2打目27/65=41.5% 裁定者 26/63,25/63")
print(f"疾風迅雷のクリ表示（命中したクリ/全打）予測{ph*cr*pc:.1%} 実測 単独5/130, 裁定者4/126")

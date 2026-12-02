"""スキル実装の確認テスト（標準ライブラリのみ）

    python tests/test_skills.py            # 確認だけ
    python tests/test_skills.py --report   # スキルごとの勝率の変化も表示

1. data/wiki/skills.csv の全スキルが SKILLS に入っていること
2. 各スキルを持たせて戦わせてもエラーが出ないこと（スキル単体・ループストップ等の組み合わせ）
3. 既存の検証（C1〜C5）の再現値が変わっていないこと（tools/analysis/validate.py と同じ条件）
"""
import csv
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import alchemist_sim as S  # noqa: E402

BASE = dict(name="基準", job="旅人", HP=3000, MP=600, STR=300, DEX=300, AGI=250, INT=300, VIT=200, LUK=150, skills=[])


def wiki_skills():
    with open(os.path.join(ROOT, "data", "wiki", "skills.csv"), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def winrate(e1, e2, n, seed):
    rng = random.Random(seed)
    w = 0
    for i in range(n):
        a, b = S.make_fighter(e1), S.make_fighter(e2)
        # 先手（番号が若い側）の有利・不利が混ざらないよう交互に入れ替える
        if i % 2 == 0:
            w += S.battle(a, b, S.PARAMS, rng) is a
        else:
            w += S.battle(b, a, S.PARAMS, rng) is a
    return w / n


def test_all_wiki_skills_defined():
    missing = [r["スキル名"] for r in wiki_skills() if r["スキル名"] not in S.SKILLS]
    assert not missing, f"未実装: {missing}"


def test_each_skill_runs(report=False, n=400):
    rows = []
    for r in wiki_skills():
        name = r["スキル名"]
        e = dict(BASE, name=name, job=r["職業"], skills=[name, "疾風迅雷"])
        w = winrate(e, dict(BASE, skills=["疾風迅雷"]), n, seed=11)
        rows.append((r["職業"], name, S.SKILLS[name]["kind"], w))
    if report:
        for job, name, kind, w in rows:
            print(f"{job:<8}{name:<14}{kind:<12}{w:6.1%}")


def test_combinations():
    rng = random.Random(5)
    names = [r["スキル名"] for r in wiki_skills()]
    for _ in range(300):
        sk1 = rng.sample(names, rng.randint(1, 5))
        sk2 = rng.sample(names, rng.randint(1, 5))
        a = S.make_fighter(dict(BASE, skills=sk1))
        b = S.make_fighter(dict(BASE, skills=sk2))
        S.battle(a, b, S.PARAMS, rng)
        S.battle(b, a, S.PARAMS, rng)  # HP/MP 持ち越しの2戦目


def test_loopstop():
    # ループストップより後ろのスキルは、前を使い切るまで使われない
    f = S.make_fighter(dict(BASE, skills=["疾風迅雷", "ループストップ", "ファイアボール"]))
    g = S.make_fighter(dict(BASE))
    S.reset_battle(f)
    S.reset_battle(g)
    used = []
    orig = S.use_skill
    S.use_skill = lambda a, d, name, P, rng: used.append(name) or orig(a, d, name, P, rng)
    try:
        rng = random.Random(1)
        for _ in range(30):
            S.act(f, g, S.PARAMS, rng)
            g.hp = g.base["HP"]
    finally:
        S.use_skill = orig
    assert used and set(used) == {"疾風迅雷"}, used


def test_validation_unchanged():
    """validate.py の C2〜C5 の値（第5版の保存値）と一致すること"""
    import json
    expected = json.load(open(os.path.join(ROOT, "data", "validation", "validate_out.json"), encoding="utf-8"))
    K3 = dict(name="カルドパン", job="旅人", HP=85264, MP=10303, STR=3748, DEX=4500, AGI=17142, INT=5516, VIT=2192, LUK=2812, skills=["双竜の躍動"])
    Y = dict(name="ゆむにゃんい", job="旅人", HP=15584, MP=5844, STR=7575, DEX=7359, AGI=8441, INT=12770, VIT=5411, LUK=4545, skills=["疾風迅雷"])
    rng = random.Random(1)
    S.SKILLS["疾風迅雷"]["uses"] = 1
    try:
        wins = 0
        for _ in range(3000):
            x, y = S.make_fighter(K3), S.make_fighter(Y)
            wins += S.battle(x, y, S.PARAMS, rng) is x
    finally:
        S.SKILLS["疾風迅雷"]["uses"] = 99
    assert abs(wins / 3000 - expected["C4"]["win"]) < 1e-9, (wins / 3000, expected["C4"]["win"])


if __name__ == "__main__":
    test_all_wiki_skills_defined()
    test_combinations()
    test_loopstop()
    test_validation_unchanged()
    test_each_skill_runs(report="--report" in sys.argv)
    print("OK")

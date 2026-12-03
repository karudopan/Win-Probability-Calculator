"""大会予想の感度分析（前提を変えて優勝確率がどう動くか）

    python tools/analysis/sens_tournament.py <出場者JSON> [--n 10000]

鷹の目の倍率、職業補正の有無、時間切れの判定、クリ率の効き方、使用回数の仮定、
トリノトリガーの解釈、吟遊詩人の発動率補正を変えて優勝確率を並べる。
"""
import argparse, copy, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'sim'))
import alchemist_sim as S

ap = argparse.ArgumentParser()
ap.add_argument("entrants")
ap.add_argument("--n", type=int, default=10000)
args = ap.parse_args()
d = json.load(open(args.entrants, encoding="utf-8"))
ents = d["entrants"] if isinstance(d, dict) else d


def run(label, P=None):
    r = S.predict(ents, args.n, P=P)
    print(f"{label:<30}" + " ".join(f"{x['win']:6.1%}" for x in r))


def normal_attack_with(factor):
    def na(a, dd, P, rng):
        a.did_attack = True
        for _ in range(2 if a.has("双竜の躍動") else 1):
            if dd.hp <= 0:
                return
            crit = rng.random() < S.crit_rate(a, dd, P)
            if S.hit_check(a, dd, False, crit, P, rng):
                if a.has("サガブレイズ"):
                    atk = a.stat("INT")
                elif a.has("鷹の目") and factor:
                    atk = a.stat("DEX") * factor
                else:
                    atk = a.stat("STR")
                S.deal(dd, S.phys_damage(atk * S.amp(a, dd, P), dd, crit, P, rng, atk))
    return na


print(" " * 30 + " ".join(f"  #{i}  " for i in range(1, len(ents) + 1)))
run("基本")
orig = S.normal_attack
S.normal_attack = normal_attack_with(1.0); run("鷹の目 DEX×1.0（旧wiki）")
S.normal_attack = normal_attack_with(None); run("鷹の目の効果なし")
S.normal_attack = orig
jb = copy.deepcopy(S.JOB_BONUS); S.JOB_BONUS.clear(); run("職業補正なし（表示値に込み）"); S.JOB_BONUS.update(jb)
run("時間切れはHP割合で判定", dict(S.PARAMS, timeout_rule="hp_ratio"))
run("クリ率の効き方を強く（指数1）", dict(S.PARAMS, crit_exp=1.0))
run("トリノトリガー MP増なし・1.05倍", dict(S.PARAMS, trino_mp=(1.0, 0.0), trino_pow=(1.05, 0.0)))
run("吟遊詩人の発動率補正なし", dict(S.PARAMS, bard_bonus=0.0))
saved = {k: v["uses"] for k, v in S.SKILLS.items() if v.get("uses") == 1}
for k in saved:
    S.SKILLS[k]["uses"] = 99
run("バフ等の使用回数も99回")
for k, v in saved.items():
    S.SKILLS[k]["uses"] = v

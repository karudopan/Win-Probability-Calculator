import sys, random, collections
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'sim'))
import alchemist_sim as S
E = S.ENTRANTS_2612
def run(label, N=6000, P=None):
    P = P or dict(S.PARAMS); rng = random.Random(11)
    ch = collections.Counter(); fin = collections.Counter()
    for _ in range(N):
        q, s, c = S.tournament(P, rng, entrants=E); ch[c] += 1; fin[tuple(s)] += 1
    top = ', '.join(f"{n} {v/N:.0%}" for n, v in ch.most_common(4))
    print(f"{label:<28} {top}   決勝カード上位: " + ', '.join(f"{a}-{b} {v/N:.0%}" for (a, b), v in fin.most_common(3)))
run('基本モデル')
jb = S.JOB_BONUS; S.JOB_BONUS = {}; run('職業補正なし（表示値に込み）'); S.JOB_BONUS = jb
P = dict(S.PARAMS); P['timeout_rule'] = 'hp_ratio'; run('時間切れ=HP割合（旧仕様）', P=P)
fb = dict(S.SKILLS['ファイアボール']); S.SKILLS['ファイアボール'].pop('rand_crit'); run('ファイアボールのクリなし'); S.SKILLS['ファイアボール'] = fb
m = dict(S.SKILLS['メテオストライク']); S.SKILLS['メテオストライク']['mp_int'] = False; run('メテオMP消費INT依存なし'); S.SKILLS['メテオストライク'] = m
r = dict(E[6]); E[6]['HP'] = 720; run('12月大会#7 HP=720（72が読み違いの場合）'); E[6].update(r)

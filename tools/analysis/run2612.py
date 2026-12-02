import sys, random, collections, json, copy
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'sim'))
import alchemist_sim as S
E = S.ENTRANTS_2612
P = dict(S.PARAMS)
if len(sys.argv) > 2: P.update(json.loads(sys.argv[2]))
N = int(sys.argv[1])
rng = random.Random(7)
qf, sf, ch = collections.Counter(), collections.Counter(), collections.Counter()
for _ in range(N):
    q, s, c = S.tournament(P, rng, entrants=E)
    qf.update(q); sf.update(s); ch[c] += 1
print(f"{'名前':<10}{'1回戦突破':>8}{'決勝進出':>8}{'優勝':>8}")
for e in E:
    n = e['name']; print(f"{n:<10}{qf[n]/N:>8.1%}{sf[n]/N:>8.1%}{ch[n]/N:>8.1%}")
# 1対1（全快・左が番号の若い側）
names = [e['name'] for e in E]
M = {}
stats = {}
for i in range(8):
    for j in range(i + 1, 8):
        w = 0; t = 0; to = 0; n = 800
        for _ in range(n):
            a, b = S.make_fighter(E[i]), S.make_fighter(E[j])
            # count turns via wrapper
            S.reset_battle(a); S.reset_battle(b)
            win = S.battle(a, b, P, rng)
            if win is a: w += 1
            if a.hp > 0 and b.hp > 0: to += 1
        M[(i, j)] = w / n; stats[(i, j)] = to / n
print('\n1対1（全快、行が番号の若い側）勝率 / 時間切れ率')
for i in range(8):
    row = []
    for j in range(8):
        if i == j: row.append('   -   ')
        elif i < j: row.append(f"{M[(i,j)]:5.0%}{'*' if stats[(i,j)]>0.05 else ' '} ")
        else: row.append(f"{1-M[(j,i)]:5.0%}{'*' if stats[(j,i)]>0.05 else ' '} ")
    print(f"{names[i]:<10}", ''.join(row))
print({f"{names[i]}-{names[j]}": round(v, 2) for (i, j), v in stats.items() if v > 0.05})

"""C5（スキルありのカルドパン 対 クマモコムシ）の集計"""
import json, collections, math, statistics
import numpy as np

E = json.load(open('eventsC5.json'))
order = json.load(open('orderC5.json'))
# --- 重複ターン除去（C3と同じ規則）
keyed = collections.defaultdict(list)
for e in E:
    keyed[(e['battle'], e['turn'])].append(e)
seen = []; keep = []; dup = 0
for (b, t), evs in sorted(keyed.items(), key=lambda kv: kv[1][0]['frame']):
    tag = evs[0]['tag']; sig = tuple((e['att'], e['tgt'], e['crit'], e['res'], e['dmg']) for e in evs)
    if any(s[0] == tag and s[1] == t and s[2] == sig and s[3] != b and abs(s[4] - evs[0]['frame']) < 200 for s in seen) and any(e['res'] == 'hit' and (e['dmg'] or 0) > 2 for e in evs):
        dup += 1; continue
    seen.append((tag, t, sig, b, evs[0]['frame'])); keep.extend(evs)
json.dump(keep, open('eventsC5d.json', 'w'), ensure_ascii=False)
print('dup turns', dup, 'events', len(keep))

K = dict(STR=3748, DEX=4500, AGI=17142, VIT=2192, LUK=2812, INT=5516)
Ku = dict(STR=14431, DEX=3295, AGI=13919, VIT=1283, LUK=2569, INT=3622)
ST = {'カルドパン': K, 'クマモコムシ': Ku}
OTHER = {'カルドパン': 'クマモコムシ', 'クマモコムシ': 'カルドパン'}


def ci(k, n):
    if n == 0: return '-'
    p = k / n; z = 1.96; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f'{100*p:.1f}% [{100*(c-h):.1f}-{100*(c+h):.1f}] n={n}'


# --- 攻撃の内訳
print(collections.Counter((e['att'], e['kind']) for e in keep).most_common(20))
# --- スキル別：回数・回避・クリ・ダメージ
rng = np.random.default_rng(0); N = 200000
U = lambda a, b: rng.uniform(a, b, N)
for att in ('カルドパン', 'クマモコムシ'):
    A = ST[att]; D = ST[OTHER[att]]
    print(f'\n===== {att}（攻撃側） DEX/AGI={A["DEX"]/D["AGI"]:.3f}')
    for kind in sorted({e['kind'] for e in keep if e['att'] == att}):
        S = [e for e in keep if e['att'] == att and e['kind'] == kind]
        casts = collections.defaultdict(list)
        for e in S: casts[(e['battle'], e['turn'])].append(e)
        nc = [e for e in S if not e['crit']]; cr = [e for e in S if e['crit']]
        agi = sum(e['res'] == 'evade_agi' for e in nc)
        print(f'-- {kind}: 攻撃 {len(S)}（{len(casts)}ターン、1ターン平均 {len(S)/max(1,len(casts)):.2f}回） クリ {ci(len(cr),len(S))}')
        print(f'   非クリAGI回避 {ci(agi,len(nc))}  クリ時AGI回避 {ci(sum(e["res"]=="evade_agi" for e in cr),len(cr))}  LUK {sum(e["res"]=="evade_luk" for e in S)} VIT {sum(e["res"]=="evade_vit" for e in S)}')
        hc = collections.Counter(len(v) for v in casts.values() if not any(x['dead'] for x in v))
        print('   1ターンの攻撃回数（撃破で終わったターン除く）', dict(sorted(hc.items())))
        d = [e['dmg'] for e in nc if e['res'] in ('hit', 'zero') and isinstance(e['dmg'], int) and e['val'] != 'ng' and e['dmg'] < 60000]
        if d: print(f'   非クリダメージ n={len(d)} 平均 {np.mean(d):.0f} 最小 {min(d)} 最大 {max(d)}')
        d = [e['dmg'] for e in cr if e['res'] in ('hit', 'zero') and isinstance(e['dmg'], int) and e['val'] != 'ng' and e['dmg'] < 90000]
        if d: print(f'   クリダメージ n={len(d)} 平均 {np.mean(d):.0f} 最小 {min(d)} 最大 {max(d)}')
        # ヒット順のダメージ（ブレード・ステラ用）
        if kind in ('ブレードジャグラー', 'ステラ・フィナーレ', 'フォーミュラーゼロ'):
            byi = collections.defaultdict(list)
            for v in casts.values():
                for i, e in enumerate(v):
                    if not e['crit'] and e['res'] == 'hit' and isinstance(e['dmg'], int) and e['val'] != 'ng': byi[i].append(e['dmg'])
            print('   ヒット順の平均', {i: (round(np.mean(x)), len(x)) for i, x in sorted(byi.items())})

# --- 行動順（C3 と比較）
seq = collections.defaultdict(dict)
for b, t, a, sk in order: seq[b][t] = (a, bool(sk))
n = collections.Counter(); tr = collections.Counter(); first = collections.Counter()
for d in seq.values():
    for t, (a, s) in d.items():
        n[a] += 1
        if t + 1 in d: tr[(a, d[t + 1][0])] += 1
    if 1 in d: first[d[1][0]] += 1
print('\n行動割合 自分', ci(n['L'], n['L'] + n['R']), '（C3 スキルなし 53.7%）')
print('自分→自分', ci(tr[('L', 'L')], tr[('L', 'L')] + tr[('L', 'R')]), '（C3 35.4%）  相手→相手', ci(tr[('R', 'R')], tr[('R', 'R')] + tr[('R', 'L')]), '（C3 24.1%）')
print('初手 自分', ci(first['L'], sum(first.values())), '（C3 58.8%）')
nx = collections.Counter()
for d in seq.values():
    for t, (a, s) in d.items():
        if t + 1 in d: nx[(a, s, d[t + 1][0] == a)] += 1
for a in ('L', 'R'):
    for s in (True, False):
        k = nx[(a, s, True)]; m = k + nx[(a, s, False)]
        print(f'  {"自分" if a=="L" else "相手"} {"スキル" if s else "通常"}の直後も同じ側: {ci(k,m)}')
# --- スキル使用の並び（スロット順の推定）
seqs = collections.defaultdict(lambda: collections.defaultdict(list))
for b, t, a, sk in sorted(order, key=lambda x: (x[0], x[1])):
    seqs[a][b].append(sk[0] if sk else '通常')
for a in ('L', 'R'):
    trn = collections.Counter()
    for s in seqs[a].values():
        sk = [x for x in s if x != '通常']
        for x, y in zip(sk, sk[1:]): trn[(x, y)] += 1
    print(f'\n{"自分" if a=="L" else "相手"} スキルの遷移（多い順）', trn.most_common(10))
    print('  最初のスキル', collections.Counter(next((x for x in s if x != '通常'), None) for s in seqs[a].values()).most_common(5))
json.dump({a: dict(v) for a, v in seqs.items()}, open('seqsC5.json', 'w'), ensure_ascii=False)
# --- 勝敗
deaths = {}
for e in keep:
    if e['dead'] and e['battle'] not in deaths: deaths[e['battle']] = (e['tgt'], e['turn'])
w = collections.Counter('自分勝ち' if t == 'クマモコムシ' else '相手勝ち' for t, _ in deaths.values())
print('\n決着', dict(w), '決着ターン平均', round(statistics.mean(t for _, t in deaths.values()), 1), 'n', len(deaths))

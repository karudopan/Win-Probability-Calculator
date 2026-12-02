import sys, random, statistics, json
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..', 'sim')); import alchemist_sim as S
K1=dict(name='カルドパン',job='旅人',HP=120936,MP=2190,STR=1045,DEX=4066,AGI=15070,INT=4912,VIT=3928,LUK=5136,skills=['双竜の躍動'])
K3=dict(name='カルドパン',job='旅人',HP=85264,MP=10303,STR=3748,DEX=4500,AGI=17142,INT=5516,VIT=2192,LUK=2812,skills=['双竜の躍動'])
A=dict(name='アルミス',job='レンジャー',HP=7400,MP=5037,STR=4261,DEX=7181,AGI=10323,INT=13945,VIT=7169,LUK=4513,skills=['アースクエイク','メテオストライク','サガブレイズ','呪縛のオーラ','双竜の躍動'])
Ku=dict(name='クマモコムシ',job='旅人',HP=80552,MP=2445,STR=14431,DEX=3295,AGI=13919,INT=3622,VIT=1283,LUK=2569,skills=['双竜の躍動'])
Y=dict(name='ゆむにゃんい',job='旅人',HP=15584,MP=5844,STR=7575,DEX=7359,AGI=8441,INT=12770,VIT=5411,LUK=4545,skills=['疾風迅雷'])
def run(a,b,n=3000,seed=1):
    rng=random.Random(seed); wins=0; T=[]; loss=[]; orig=S.act
    for _ in range(n):
        x,y=S.make_fighter(a),S.make_fighter(b); cnt=[0]
        def act2(p,q,P,r): cnt[0]+=1; return orig(p,q,P,r)
        S.act=act2; w=S.battle(x,y,S.PARAMS,rng); S.act=orig
        wins+= w is x; T.append(cnt[0]); loss+=[x.base['HP']-x.hp, y.base['HP']-y.hp]
    return wins/n, statistics.mean(T), statistics.mean(loss)
out={}
w,t,l=run(K1,K1,600); out['C1']=dict(win=None,turns=t,hploss=l); print(f'C1 ミラー: 決着ターン {t:.0f}（観測 100）、100ターンのHP減少 {l:.0f}（観測 4,504）')
K5=dict(K3,skills=['疾風迅雷','追撃の矢','フォーミュラーゼロ','ブレードジャグラー','ステラ・フィナーレ'])
Ku5=dict(Ku,skills=['疾風迅雷','追撃の矢','ステラ・フィナーレ','ブレードジャグラー','フォーミュラーゼロ'])
for key,a,b,ow,ot,n in (('C2',K1,A,0/87,9.4,87),('C3',K3,Ku,5/68,29.4,68),('C4',K3,Y,55/78,28.1,78),('C5',K5,Ku5,20/97,14.5,97)):
    S.SKILLS['疾風迅雷']['uses']=1 if key=='C4' else 99
    w,t,l=run(a,b); out[key]=dict(win=w,turns=t)
    print(f'{key} {b["name"]}: 自分の勝率 予測 {w:.1%} ／ 観測 {ow:.1%}（{n}戦）  決着ターン 予測 {t:.1f} ／ 観測 {ot}')
json.dump(out,open('validate_out.json','w'),ensure_ascii=False)

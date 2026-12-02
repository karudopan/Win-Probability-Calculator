import json, math, numpy as np
from scipy.optimize import minimize
E1=json.load(open('events.json')); E2=json.load(open('events84.json')); E3=json.load(open('eventsC3d.json')); E4=json.load(open('eventsC4d.json'))
ST={'K1':dict(STR=1045,DEX=4066,AGI=15070,VIT=3928,LUK=5136),'A':dict(STR=4261,DEX=7181,AGI=10323,VIT=7169,LUK=4513),
    'K3':dict(STR=3748,DEX=4500,AGI=17142,VIT=2192,LUK=2812),'Ku':dict(STR=14431,DEX=3295,AGI=13919,VIT=1283,LUK=2569),
    'Y':dict(STR=7575,DEX=7359,AGI=8441,VIT=5411,LUK=4545)}
G=[('C1 自→ミラー',E1,None,None,'K1','K1'),('C2 自→アルミス',E2,'カルドパン','アルミス','K1','A'),('C2 アルミス→自',E2,'アルミス','カルドパン','A','K1'),
   ('C3 自→クマモ',E3,'カルドパン','クマモコムシ','K3','Ku'),('C3 クマモ→自',E3,'クマモコムシ','カルドパン','Ku','K3'),
   ('C4 自→ゆむ',E4,'カルドパン','ゆむにゃんい','K3','Y'),('C4 ゆむ→自',E4,'ゆむにゃんい','カルドパン','Y','K3')]
R=[]
for name,E,att,tgt,sa,sd in G:
    S=[e for e in E if (att is None or (e['att']==att and e['tgt']==tgt)) and e.get('kind','通常')=='通常']
    a,d=ST[sa],ST[sd]
    nc=[e for e in S if not e['crit']]; cr=[e for e in S if e['crit']]
    c=lambda X,r: sum(e['res']==r for e in X)
    R.append(dict(name=name,r=a['DEX']/d['AGI'],lr=a['LUK']/d['LUK'],ld=d['LUK']/a['DEX'],vd=d['VIT']/a['DEX'],
        n=len(nc),agi=c(nc,'evade_agi'),luk=c(nc,'evade_luk'),vit=c(nc,'evade_vit'),
        nc_=len(cr),cagi=c(cr,'evade_agi'),cluk=c(cr,'evade_luk'),cvit=c(cr,'evade_vit'),ntot=len(S),ncrit=len(cr)))
json.dump(R,open('fitpoints.json','w'),ensure_ascii=False)
L=lambda p: math.log(min(max(p,1e-9),1-1e-9))
# --- minor evade order models
def nll_minor(p,order):
    kl,kv=p; s=0
    for w in R:
        pl=min(.3,kl*w['ld']); pv=min(.3,kv*w['vd'])
        if order=='first':   # LUK, VIT before AGI (unconditional)
            n=w['n']; s-= w['luk']*L(pl)+(n-w['luk'])*L(1-pl)
            n2=n-w['luk']; s-= w['vit']*L(pv)+(n2-w['vit'])*L(1-pv)
        else:                # after AGI pass
            n=w['n']-w['agi']; s-= w['luk']*L(pl)+(n-w['luk'])*L(1-pl)
            n2=n-w['luk']; s-= w['vit']*L(pv)+(n2-w['vit'])*L(1-pv)
    return s
for order in ('first','after'):
    r=minimize(nll_minor,[0.03,0.03],args=(order,),method='Nelder-Mead'); print('minor',order,'k_LUK,k_VIT =',np.round(r.x,4),'NLL',round(r.fun,1))
# --- AGI hit models (denominator: attacks not evaded by LUK/VIT => 'first' order)
def nll_hit(p,model):
    s=0
    for w in R:
        n=w['n']-w['luk']-w['vit']; x=w['r']
        h={'lin':lambda: p[0]*x,'aff':lambda: p[0]+p[1]*x,'pow':lambda: p[0]*x**p[1],'roll':lambda: (x/p[0])/2 if x<p[0] else 1-p[0]/(2*x)}[model]()
        h=min(.999,max(.001,h)); s-= (n-w['agi'])*L(h)+w['agi']*L(1-h)
    return s
for model,x0 in (('lin',[1.3]),('aff',[0.05,1.15]),('pow',[1.1,0.9]),('roll',[0.37])):
    r=minimize(nll_hit,x0,args=(model,),method='Nelder-Mead'); print('hit',model,np.round(r.x,4),'NLL',round(r.fun,1))
# --- crit hit
def nll_ch(p):
    s=0
    for w in R:
        n=w['nc_']-w['cluk']-w['cvit']; h=min(.999,max(.001,p[0]*w['r'])); s-= (n-w['cagi'])*L(h)+w['cagi']*L(1-h)
    return s
r=minimize(nll_ch,[2.4],method='Nelder-Mead'); print('crit hit k',np.round(r.x,4))
# --- crit rate
def nll_cr(p):
    s=0
    for w in R:
        q=min(.5,max(1e-4,p[0]*w['lr']**p[1])); s-= w['ncrit']*L(q)+(w['ntot']-w['ncrit'])*L(1-q)
    return s
r=minimize(nll_cr,[0.08,1.0],method='Nelder-Mead'); print('crit rate base,exp',np.round(r.x,4),'NLL',round(r.fun,1))
r2=minimize(lambda p: nll_cr([p[0],1.0]),[0.08],method='Nelder-Mead'); print('  exp fixed 1: base',np.round(r2.x,4),'NLL',round(r2.fun,1))
for w in R: print(f"  {w['name']}: LUK比 {w['lr']:.2f} 観測 {w['ncrit']/w['ntot']:.1%} 予測 {r.x[0]*w['lr']**r.x[1]:.1%} | DEX/AGI {w['r']:.3f} 回避 {w['agi']/(w['n']-w['luk']-w['vit']):.1%}")

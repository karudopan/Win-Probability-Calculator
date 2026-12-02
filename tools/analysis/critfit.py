import json, numpy as np
rng=np.random.default_rng(0); N=300000
E1=json.load(open('events.json')); E2=json.load(open('events84.json')); E3=json.load(open('eventsC3d.json'))
ok=lambda e: e['crit'] and e['res'] in('hit','zero') and isinstance(e['dmg'],int) and e['val']!='ng' and e['dmg']<50000
def cd(E,att,tgt): return np.array([e['dmg'] for e in E if ok(e) and e['att']==att and e['tgt']==tgt and e.get('kind','通常')=='通常'],float)
D={'C1 自→ミラー':(np.array([e['dmg'] for e in E1 if ok(e)],float),1045,3928),
   'C2 自→アルミス':(cd(E2,'カルドパン','アルミス'),1045,7169),
   'C2 アルミス→自(INT)':(cd(E2,'アルミス','カルドパン'),13945,3928),
   'C3 自→クマモ':(cd(E3,'カルドパン','クマモコムシ'),3748,1283),
   'C3 クマモ→自':(cd(E3,'クマモコムシ','カルドパン'),14431,2192)}
def sim(a,v,al,B,dl,dh):
    x=a*rng.uniform(al,1,N)+B*a-v*rng.uniform(dl,dh,N)
    return np.where(x<=0,rng.integers(0,3,N),np.floor(x))
def score(p):
    s=0
    for k,(d,a,v) in D.items():
        m=np.sort(sim(a,v,*p)); xs=np.sort(d)
        s+=np.abs(np.searchsorted(m,xs,side='right')/N-np.arange(1,len(xs)+1)/len(xs)).max()*np.sqrt(len(xs))
    return s
if __name__=='__main__':
    for k,(d,a,v) in D.items(): print(k,'n',len(d),'mean',round(d.mean()),'min',d.min(),'max',d.max(),'<=2:',int((d<=2).sum()))
    res=[]
    for al in (0.5,0.55,0.6,0.66):
        for dm in np.arange(0.5,1.01,0.05):
            res.append((score((al,2.0,0.5*dm,dm)),al,2.0,round(0.5*dm,3),round(dm,3)))
        for dl,dh in [(0.33,0.66),(0.25,0.75),(0.3,0.7),(0.0,1.0),(0.25,0.5),(0.0,0.66)]:
            res.append((score((al,2.0,dl,dh)),al,2.0,dl,dh))
    res.sort()
    for r in res[:8]: print([round(x,3) for x in r])
    best=res[0][1:]
    for k,(d,a,v) in D.items():
        m=sim(a,v,*best); print(f'  {k}: model mean {m.mean():.0f} p0.5 {np.percentile(m,0.5):.0f} p99.5 {np.percentile(m,99.5):.0f} <=2 {np.mean(m<=2):.2f} | obs mean {d.mean():.0f} min {d.min():.0f} max {d.max():.0f} <=2 {np.mean(d<=2):.2f}')
    old=(0.66,2.0,0.35,0.7)
    print('old model (atk U.66-1, def VIT*0.7*U.5-1) score',round(score(old),2),' best',round(res[0][0],2))
    for k,(d,a,v) in D.items():
        m=sim(a,v,*old); print(f'  old {k}: model mean {m.mean():.0f} p0.5 {np.percentile(m,0.5):.0f} p99.5 {np.percentile(m,99.5):.0f}')

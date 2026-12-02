import json, collections, sys
from parse_gen import parse
tags=sys.argv[1].split(','); L,R,PET=sys.argv[2],sys.argv[3],sys.argv[4]
names=[L,R,PET]
E=[]; unk=collections.Counter(); val=collections.Counter(); bad=[]; order=[]
for tag in tags:
    B=json.load(open(f'p2_{tag}.json'))
    M=[]
    for b in B:
        ts=sorted(int(t) for t in b['turns'])
        if M and ts and ts[0]>1 and b['t0']-M[-1]['t0']<8:
            for t,v in b['turns'].items():
                if t not in M[-1]['turns']: M[-1]['turns'][t]=v
        else: M.append(b)
    for bi,b in enumerate(M):
        ts=sorted(int(t) for t in b['turns']); prev=None; prevt=None
        for t in ts:
            T=b['turns'][str(t)]; evs,u,sk=parse(T,names)
            for x in u: unk[x]+=1
            hp=T['hp']; v='nochk'
            if prev and prevt==t-1:
                dL=prev[0]-hp[0]; dR=prev[1]-hp[1]
                sL=sum((e['dmg'] or 0) for e in evs if e['tgt']==L and e['res'] in('hit','zero'))
                sR=sum((e['dmg'] or 0) for e in evs if e['tgt']==R and e['res'] in('hit','zero'))
                okL= dL==sL or (hp[0]==0 and sL>=prev[0]); okR= dR==sR or (hp[1]==0 and sR>=prev[1])
                if any(e['res']=='hit' and e['dmg'] is None for e in evs): v='dmg_unread'
                else:
                    v='ok' if okL and okR else 'ng'
                    if v=='ng': bad.append((tag,bi,t,T['actor'],prev,hp,[(e['att'],e['tgt'],e['crit'],e['res'],e['dmg']) for e in evs]))
            val[v]+=1
            for k,e in enumerate(evs): e.update(tag=tag,battle=f'{tag}-{bi:02d}',turn=t,actor=T['actor'],val=v,frame=T['frame'],idx=k)
            E.extend(evs); order.append((f'{tag}-{bi:02d}',t,T['actor'],sk))
            prev=hp; prevt=t
out=sys.argv[5]
json.dump(E,open(f'events{out}.json','w'),ensure_ascii=False); json.dump(order,open(f'order{out}.json','w'))
print('turns',sum(val.values()),'val',dict(val),'events',len(E))
for x in bad[:15]: print(' NG',x)
print('unknown',unk.most_common(15))
print(collections.Counter((e['att'],e['tgt'],e['kind'],e['crit'],e['res']) for e in E).most_common(30))

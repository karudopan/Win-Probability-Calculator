import json, glob, collections, os, numpy as np, sys
from PIL import Image
from seg import actions
tag=sys.argv[1]
frames=[json.load(open(f)) for f in sorted(glob.glob(f'h{tag}/*.json'))]; idx=[f['i'] for f in frames]
sh=json.load(open(f'a{tag}.json'))['shifts']; err={i:e for i,_,e in sh}
MAXL,MAXR=int(sys.argv[2]),int(sys.argv[3])
# fix turn numbers by consecutiveness
for f in frames:
    bs=f['bars']; offs=collections.Counter(b['turn']-k for k,b in enumerate(bs) if b['turn'] and 1<=b['turn']<=100)
    o=offs.most_common(1)[0][0] if offs else None
    for k,b in enumerate(bs): b['t']=(o+k) if o is not None and 1<=o+k<=100 else None
# segments
seg=[0]
for k in range(1,len(frames)):
    a,b=idx[k-1],idx[k]
    seg.append(seg[-1] if all(err.get(j,0)<8 for j in range(a+1,b+1)) else seg[-1]+1)
def sigof(ks):
    m=collections.defaultdict(collections.Counter)
    for k in ks:
        for b in frames[k]['bars']:
            if b['t'] and b['hpL'] is not None and b['hpR'] is not None:
                m[b['t']][(b['hpL'],b['hpR'],b['actor'])]+=1
    return {t:c.most_common(1)[0][0] for t,c in m.items()}
groups=collections.defaultdict(list)
for k,s in enumerate(seg): groups[s].append(k)
G=[groups[s] for s in sorted(groups)]
G=[g for g in G if sigof(g)]
# merge adjacent if overlaps agree; merge any pair sharing a unique (non-full) key
def agree(A,B,adjacent):
    ov=[t for t in A if t in B]
    if not ov: return False
    if not all(A[t]==B[t] for t in ov): return False
    if adjacent: return True
    return any(A[t][0]!=MAXL for t in ov)
changed=True
while changed:
    changed=False
    for i in range(len(G)):
        for j in range(i+1,len(G)):
            if agree(sigof(G[i]),sigof(G[j]),j==i+1):
                G[i]=G[i]+G[j]; del G[j]; changed=True; break
        if changed: break
print('battles',len(G))
cache_f=f'actcache{tag}.json'; cache=json.load(open(cache_f)) if os.path.exists(cache_f) else {}
END=('木の棒','もう一度','は倒れた','敗北','勝利','逃走')
out=[]
for gi,g in enumerate(G):
    m=sigof(g); cand=collections.defaultdict(list)
    for k in g:
        bs=frames[k]['bars']
        for j,b in enumerate(bs):
            t=b['t']
            if not t or b['actor']=='?' or not b['box_end']: continue
            if (b['hpL'],b['hpR'],b['actor'])!=m.get(t): continue
            y0=b['box_end']+5
            if j+1<len(bs): y1=bs[j+1]['b0']; last=False
            else: y1=1950; last=True
            if y1-y0<40: continue
            cand[t].append((last,abs((y0+y1)/2-1050),idx[k],y0,y1,b['actor']))
    turns={}
    for t,cs in cand.items():
        cs.sort()
        for last,dist,i,y0,y1,act in cs[:4]:
            key=f'{i}_{y0}_{y1}_{act}'
            if key not in cache:
                im=Image.open(f'fr{tag}/{i:05d}.jpg').convert('RGB'); a=np.array(im)
                cache[key]=actions(im,a,y0,y1,act)
                if len(cache)%60==0: json.dump(cache,open(cache_f,'w'),ensure_ascii=False)
            ls=cache[key]
            if last:
                def isend(t): return any(w in t for w in ('敗北','北した','もう一度','勝利','逃走','街に戻','勝負')) or ('倒れ' in t and 'べん' not in t)
                cut=[n for n,l in enumerate(ls) if isend(l['t'])]
                if not cut: continue
                ls=ls[:cut[0]+1]
            turns[t]={'frame':i,'hp':[m[t][0],m[t][1]],'actor':act,'lines':ls,'last':last}; break
    out.append({'battle':gi,'t0':min(idx[k] for k in g)/10,'turns':turns,'maxturn':max(m)})
json.dump(cache,open(cache_f,'w'),ensure_ascii=False)
json.dump(out,open(f'p2_{tag}.json','w'),ensure_ascii=False)
print('saved')
for o in out: print(o['battle'],o['t0'],'maxturn',o['maxturn'],'read',sorted(int(t) for t in o['turns']))

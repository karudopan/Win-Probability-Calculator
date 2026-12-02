import numpy as np
rng=np.random.default_rng(1)
obs={'C1':(1.0,dict(share=.506,LL=.258,RR=.238,first=.389),18),'C3':(17142/13919,dict(share=.537,LL=.354,RR=.241,first=.588),68),
     'C2':(15070/10323,dict(share=.549,LL=.356,RR=.191,first=.682),88),'C4':(17142/8441,dict(share=.628,LL=.483,RR=.155,first=.910),78)}
def simstats(ratio,p,lo,k,mode,nb=800,L=30):
    ag=np.array([ratio,1.0])**p; T=k*ag.max(); a=np.zeros((nb,L),int)
    for b in range(nb):
        g=np.zeros(2); n=0
        while n<L:
            g+=ag*rng.uniform(lo,1,2); r=np.where(g>=T)[0]
            if len(r):
                i=r[np.argmax(g[r])]; a[b,n]=i; n+=1
                g[i]= g[i]-T if mode=='carry' else 0.0
    return dict(share=(a==0).mean(),LL=((a[:,:-1]==0)&(a[:,1:]==0)).sum()/(a[:,:-1]==0).sum(),RR=((a[:,:-1]==1)&(a[:,1:]==1)).sum()/(a[:,:-1]==1).sum(),first=(a[:,0]==0).mean())
def err(out):
    e=0
    for k,(r,o,nf) in obs.items():
        s=out[k]; e+=6*(s['share']-o['share'])**2+(s['LL']-o['LL'])**2+(s['RR']-o['RR'])**2+(nf/80)*(s['first']-o['first'])**2
    return e
if __name__=='__main__':
    res=[]
    for mode in ('carry','reset'):
        for p in (0.6,0.8,1.0,1.3,1.6):
            for lo in (0.0,):
                for k in (0.15,0.3,0.5,0.7,1.0):
                    out={kk:simstats(r,p,lo,k,mode) for kk,(r,o,nf) in obs.items()}
                    res.append((err(out),mode,p,lo,k,out))
    res.sort(key=lambda x:x[0])
    for e,mode,p,lo,k,out in res[:4]:
        print(f'誤差 {e:.4f} {mode} AGI指数{p} 閾値{k}')
        for kk,s in out.items(): print('   ',kk,{m:round(v,3) for m,v in s.items()},'観測',obs[kk][1])

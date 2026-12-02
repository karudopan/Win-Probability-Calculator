import numpy as np, subprocess, sys, json
vid, out = sys.argv[1], sys.argv[2]
W,H=270,585
cmd=['ffmpeg','-v','error','-i',vid,'-vf','fps=10,scale=270:585,format=gray','-f','rawvideo','-']
raw=subprocess.run(cmd,capture_output=True).stdout
n=len(raw)//(W*H); fr=np.frombuffer(raw,np.uint8)[:n*W*H].reshape(n,H,W).astype(np.int16)
top,bot=40,485   # content region in scaled px (full: 160..1940)
res=[]
for i in range(1,n):
    a=fr[i-1]; b=fr[i]
    best=(1e9,0)
    for dy in range(-120,121):
        # content moved up by dy: b[y] == a[y+dy]
        y0=max(top,top-dy); y1=min(bot,bot-dy)
        if y1-y0<150: continue
        d=np.abs(b[y0:y1,10:260]-a[y0+dy:y1+dy,10:260]).mean()
        if d<best[0]: best=(d,dy)
    res.append((i,best[1],round(float(best[0]),2)))
json.dump({'n':n,'shifts':res},open(out,'w'))

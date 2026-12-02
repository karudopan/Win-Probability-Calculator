import numpy as np, subprocess, sys, json, os
from PIL import Image
vid, aj, tag = sys.argv[1], sys.argv[2], sys.argv[3]
sh=json.load(open(aj))['shifts']; n=len(sh)+1
keep=set([0,n-1]); acc=0
for i,dy,err in sh:
    if err>=8: keep.add(i-1); keep.add(i); acc=0; continue
    acc+=abs(dy)
    if acc>=150: keep.add(i); acc=0
keep=sorted(keep); json.dump(keep,open(f'keep{tag}.json','w'))
os.makedirs(f'fr{tag}',exist_ok=True)
W,H=1080,2340; fs=W*H*3
p=subprocess.Popen(['ffmpeg','-v','error','-i',vid,'-vf','fps=10','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
ks=set(keep); i=0
while True:
    buf=p.stdout.read(fs)
    if len(buf)<fs: break
    fn=f'fr{tag}/{i:05d}.jpg'
    bad=False
    if i in ks and os.path.exists(fn):
        try: Image.open(fn).load()
        except Exception: bad=True
    if i in ks and (bad or not os.path.exists(fn)):
        Image.fromarray(np.frombuffer(buf,np.uint8).reshape(H,W,3)).save(fn,quality=93)
    i+=1
print(tag,'extract done',len(keep))

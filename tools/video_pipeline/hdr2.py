import json, os, sys, numpy as np
from PIL import Image
from seg import bars
from seg2 import header2
tag,part,nparts=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
keep=json.load(open(f'keep{tag}.json')); os.makedirs(f'h{tag}',exist_ok=True)
for n,i in enumerate(keep):
    if n%nparts!=part: continue
    out=f'h{tag}/{i:05d}.json'
    if os.path.exists(out): continue
    im=Image.open(f'fr{tag}/{i:05d}.jpg').convert('RGB'); a=np.array(im)
    hs=[]
    for b0,b1 in bars(a):
        h=header2(im,a,b0,b1); h.update(b0=int(b0),b1=int(b1)); hs.append(h)
    json.dump({'i':i,'bars':hs},open(out,'w'))

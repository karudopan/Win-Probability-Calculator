import numpy as np, re
from PIL import Image
from seg import bars, ocr, actions, lines_of
def box_end(a,b1):
    # box rows are lighter than page background; find first run of 6 bg rows after b1
    col=a[:, 1045:1070].astype(int).mean(axis=(1,2))  # right margin outside box? use inside-box strip instead
    strip=a[:, 46:56].astype(int).mean(axis=(1,2))
    y=b1+20; H=a.shape[0]; run=0
    while y<H:
        v=strip[y]
        if abs(v-200)<5: run+=1
        else: run=0
        if run>=6: return y-6
        y+=1
    return None
def num(img,x0,y0,x1,y1):
    c=img.crop((x0,y0,x1,y1)).convert('L').point(lambda v:0 if v<130 else 255)
    s=ocr(c,'eng',6,'0123456789HP:/')
    ns=re.findall(r'\d+',s)
    return [int(n) for n in ns]
def header2(im,a,b0,b1):
    t=im.crop((300,b0,780,b1)).convert('L').point(lambda v:0 if v>190 else 255)
    m=re.search(r'(\d+)',ocr(t,'jpn',7).replace(' ',''))
    tn=int(m.group(1)) if m else None
    be=box_end(a,b1)
    L=num(im,288,b1+5,545,b1+120)
    R=num(im,785,b1+5,1040,b1+115)
    P=num(im,785,b1+125,1040,b1+235) if be and be-b1>180 else []
    blue=[]
    for x0,x1 in ((50,285),(548,785)):
        r=a[b1+55:b1+130,x0:x1].astype(int)
        blue.append(int(((r[...,2]>140)&(r[...,0]<90)&(r[...,1]<90)).sum()))
    actor='L' if blue[0]>blue[1]*3 and blue[0]>30 else ('R' if blue[1]>blue[0]*3 and blue[1]>30 else '?')
    return {'turn':tn,'hpL':L[0] if L else None,'hpR':R[0] if R else None,'hpP':P[0] if P else None,'actor':actor,'box_end':be}

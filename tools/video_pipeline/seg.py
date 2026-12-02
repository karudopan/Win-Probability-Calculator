import numpy as np, subprocess, re
from PIL import Image, ImageOps
TOP,BOT=150,1950
def bars(a):
    # a: HxWx3 uint8 ; bar rows: gray ~ (115-135) at both x=70 and x=1010, low saturation
    cols=a[:, [70,300,780,1010], :].astype(int)
    m=((cols.max(axis=2)-cols.min(axis=2))<14) & (cols.mean(axis=2)>108) & (cols.mean(axis=2)<140)
    row=m.all(axis=1)
    out=[];y=0;H=a.shape[0]
    while y<H:
        if row[y]:
            y0=y
            while y<H and row[y]: y+=1
            if 40<=y-y0<=75: out.append((y0,y))
        y+=1
    return [b for b in out if b[0]>=TOP-60 and b[1]<=BOT+60]
def ocr(img,lang='eng',psm=6,wl=None):
    cfg=['--psm',str(psm)]
    if wl: cfg+=['-c','tessedit_char_whitelist='+wl]
    p=subprocess.run(['tesseract','stdin','stdout','-l',lang]+cfg,input=_png(img),capture_output=True)
    return p.stdout.decode('utf8','ignore').strip()
import io
def _png(img):
    b=io.BytesIO(); img.save(b,'PNG'); return b.getvalue()
def header(im,a,b0,b1):
    W=a.shape[1]
    t=im.crop((300,b0,780,b1)).convert('L'); t=t.point(lambda v:0 if v>190 else 255)
    turn=ocr(t,'jpn',7)
    m=re.search(r'(\d+)',turn.replace(' ',''))
    tn=int(m.group(1)) if m else None
    hp=[]
    for x0,x1 in ((288,545),(785,1040)):
        c=im.crop((x0,b1+5,x1,b1+115)).convert('L').point(lambda v:0 if v<120 else 255)
        s=ocr(c,'eng',6,'0123456789HP:/')
        nums=re.findall(r'\d+',s)
        hp.append(int(nums[0]) if nums else None)
    blue=[]
    for x0,x1 in ((50,285),(548,785)):
        r=a[b1+55:b1+130,x0:x1].astype(int)
        blue.append(int(((r[...,2]>140)&(r[...,0]<90)&(r[...,1]<90)).sum()))
    actor='L' if blue[0]>blue[1]*3 and blue[0]>30 else ('R' if blue[1]>blue[0]*3 and blue[1]>30 else '?')
    return tn,hp,actor,blue

def lines_of(a,y0,y1,x0,x1=1050):
    r=a[y0:y1,x0:x1].astype(int)
    g=r.mean(axis=2)
    dark=(g<150)
    red=(r[...,0]>180)&(r[...,1]<80)&(r[...,2]<80)
    prof=dark.sum(axis=1)
    out=[];y=0;n=len(prof)
    while y<n:
        if prof[y]>2:
            s=y
            while y<n and prof[y]>2: y+=1
            if y-s>=12: out.append((y0+s,y0+y))
        y+=1
    return out
def actions(im,a,y0,y1,actor):
    x0=183 if actor=='L' else 220
    res=[]
    for s,e in lines_of(a,y0,y1,x0):
        c=im.crop((x0,max(s-4,0),1050,e+4)).convert('L').point(lambda v:0 if v<150 else 255)
        txt=ocr(c,'jpn',7).replace(' ','')
        r=a[s:e,x0:1050].astype(int)
        red=(r[...,0]>180)&(r[...,1]<80)&(r[...,2]<80)
        num=None
        if red.sum()>30:
            xs=np.where(red.any(axis=0))[0]
            rc=im.crop((x0+xs.min()-6,s-4,x0+xs.max()+6,e+4)).convert('L').point(lambda v:0 if v<170 else 255)
            d=ocr(rc,'eng',7,'0123456789')
            num=int(d) if d.isdigit() else d
        res.append({'y':s,'h':e-s,'t':txt,'red':num})
    return res

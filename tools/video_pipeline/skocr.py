import sys, subprocess, io
from PIL import Image
for f in sys.argv[1:]:
    im=Image.open(f).convert('L').crop((180,150,1050,2000)).point(lambda v:0 if v<165 else 255)
    b=io.BytesIO(); im.save(b,'PNG')
    t=subprocess.run(['tesseract','stdin','stdout','-l','jpn','--psm','6'],input=b.getvalue(),capture_output=True).stdout.decode('utf8','ignore').replace(' ','')
    ls=t.split('\n')
    for i,l in enumerate(ls):
        if '発動' in l: print(f, l, '|', ls[i+1] if i+1<len(ls) else '')

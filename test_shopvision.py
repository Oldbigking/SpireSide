from shopvision import *
from PIL import Image,ImageDraw,ImageFont
def screen(gold,removed=()):
    im=Image.new('RGB',(1280,720),(35,22,20))
    d=ImageDraw.Draw(im);font=ImageFont.truetype('arialbd.ttf',34)
    d.text((260,20),str(gold),font=font,fill='yellow')
    for i,p in enumerate([48,61,75,94,82,57]):
        if i in removed:continue
        x=170+i*160
        d.rectangle((x-20,190,x+65,312),fill=(155,93,186))
        d.text((x,320),str(p),font=font,fill='yellow')
    return read(im)
a=screen(200);b=screen(152,[0]);c=screen(91,[0,1])
labels=['买 DEFY (48)','买 OTHER (61)','离开']
assert identify(a,b,labels)==0,(a[:2],b[:2])
assert identify(b,c,labels[1:])==0
assert identify(a,c,labels+['买 THIRD (109)']) is None
assert identify(a,b,labels+['买 SAME (48)']) is None
assert identify(a,(152,a[1],a[2]),labels) is None
assert identify(a,(200,b[1],b[2]),labels) is None
assert identify(a,(None,b[1],b[2]),labels) is None
assert identify(a,(152,b[1],a[2]),labels) is None
print('8 shop checks passed')

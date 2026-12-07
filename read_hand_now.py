import torch
import time
import gameio as u
from shopvision import capture,read
for x in [256,328,400,472,544]:
    u.send(x,422)
    time.sleep(.35)
    im=capture();w,h=im.size
    print(x, [s for s,a,b in read(im.crop((w*.18,h*.56,w*.82,h*.92)),'boxes') if b<.7][:9],flush=True)
u.send(80,120)

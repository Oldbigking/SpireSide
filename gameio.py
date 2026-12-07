"""Window-scoped input for the authorized five-run test. Coordinates 800 x 450."""
import ctypes as c,time,sys,psutil
from ctypes import wintypes as w
from settings import DATA_ROOT
from pathlib import Path
from shopvision import capture
D=DATA_ROOT / 'five';D.mkdir(exist_ok=True)
u=c.windll.user32
u.SetProcessDPIAware()
u.FindWindowW.restype=w.HWND
def window():
    h=w.HWND(u.FindWindowW(None,'Slay the Spire 2'))
    pid=w.DWORD();u.GetWindowThreadProcessId(h,c.byref(pid))
    if not h or psutil.Process(pid.value).name().lower()!='slaythespire2.exe':raise RuntimeError('game unavailable')
    if (D/'STOP').exists():raise RuntimeError('stopped')
    if u.IsIconic(h):
        u.ShowWindow(h,4)
        time.sleep(.35)
        if u.IsIconic(h):raise RuntimeError('game minimized')
    return h
def shot():
    window()
    return capture().resize((800,450))
def point(h,x,y):
    rect=w.RECT();u.GetWindowRect(h,c.byref(rect));cl=w.RECT();u.GetClientRect(h,c.byref(cl))
    px=int(x*cl.right/800);py=int(y*(rect.bottom-rect.top)/450)-(rect.bottom-rect.top-cl.bottom)
    if not 0<=px<cl.right or not 0<=py<cl.bottom:raise ValueError((px,py))
    return px,py
def send(x,y,msg=512,flag=0):
    h=window();px,py=point(h,x,y)
    if msg==512 and u.GetForegroundWindow()==h.value:
        p=w.POINT(px,py);u.ClientToScreen(h,c.byref(p));u.SetCursorPos(p.x,p.y)
    u.PostMessageW(h,msg,flag,px|(py<<16))
def click(x,y):
    send(x,y);time.sleep(.12);send(x,y,513,1);time.sleep(.08);send(x,y,514)
def drag(x,y,a,b):
    send(x,y);time.sleep(.12);send(x,y,513,1);time.sleep(.12)
    for j in range(1,9):send(x+(a-x)*j/8,y+(b-y)*j/8,512,1);time.sleep(.026)
    time.sleep(.12);send(a,b,514)
if __name__=='__main__':
    pts=list(map(float,sys.argv[1:]))
    if len(pts)==2:click(*pts)
    if len(pts)==4:drag(*pts)
    if pts:time.sleep(.8)
    shot().save(D/'screen.png')

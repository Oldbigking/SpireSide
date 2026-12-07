"""Local shop-only observer. Coordinates normalized to window dimensions."""
import re,time
import json
from settings import DATA_ROOT
from pathlib import Path
_cards=json.loads((DATA_ROOT / 'game/res/localization/zhs/cards.json').read_bytes())
_titles={v for k,v in _cards.items() if k.endswith('.title')}
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import ImageGrab

def capture():
    import ctypes as ct,psutil
    from ctypes import wintypes as w
    u=ct.windll.user32
    u.FindWindowW.restype=w.HWND
    h=u.FindWindowW(None,'Slay the Spire 2')
    pid=w.DWORD()
    if not h or u.IsIconic(w.HWND(h)):raise ValueError('游戏窗口不可见')
    u.GetWindowThreadProcessId(w.HWND(h),ct.byref(pid))
    if psutil.Process(pid.value).name().lower()!='slaythespire2.exe':raise ValueError('窗口不符')
    from windows_capture import WindowsCapture
    from threading import Event
    from PIL import Image
    cap=WindowsCapture(window_hwnd=h,cursor_capture=False)
    ready=Event();result=[]
    @cap.event
    def on_frame_arrived(frame,capture_control):
        if not result:
            pixels=frame.frame_buffer
            buffer=pixels if pixels.flags.c_contiguous else pixels.tobytes()
            result.append(Image.frombytes('RGB',(pixels.shape[1],pixels.shape[0]),buffer,'raw','BGRX'))
        capture_control.stop();ready.set()
    @cap.event
    def on_closed():ready.set()
    ctl=cap.start_free_threaded()
    try:
        if not ready.wait(3):ctl.stop()
        ctl.wait()
    except Exception as exc:
        raise ValueError('没有收到窗口画面') from exc
    if not result:raise ValueError('没有收到窗口画面')
    return result.pop()

ocr=None
def read(im,text_only=False):
    global ocr
    if ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        ocr=RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1,det_limit_side_len=1280,det_limit_type='max')
    im=im.convert('RGB');im.thumbnail((1600,1000))
    w,h=im.size
    rows,_=ocr(np.asarray(im)[:,:,::-1].copy(),use_cls=False)
    if text_only=='boxes':
        return [(s,*(np.mean(box,axis=0)/[w,h])) for box,s,p in rows or [] if float(p)>.8]
    if text_only:
        out=[s for _,s,p in rows or [] if float(p)>.82]
        for box,s,p in rows or []:
            x,y=box[0]
            if not (.08*w<x<.3*w and .54*h<y<.79*h and re.fullmatch(r'\d+/\d+',s)):continue
            for b,num,q in rows:
                if num.isdigit() and float(q)>.84 and 0<x-b[0][0]<.065*w and abs(y-b[0][1])<.014*h:
                    out.append('block:'+num)
        return out
    gold=[];slots=[]
    for box,s,score in rows or []:
        s=s.strip().lstrip('@©')
        if float(score)<.87 or not re.fullmatch(r'[0-9]{1,4}',s.strip()):continue
        x,y=np.mean(box,axis=0)/[w,h]
        if .16<x<.29 and y<.12:gold.append(int(s))
        elif .15<y<.96:slots.append((int(s),x,y))
    titles=[(s,*(np.mean(box,axis=0)/[w,h])) for box,s,p in rows or [] if s in _titles and float(p)>.80]
    return (gold[0] if len(gold)==1 else None,slots,np.asarray(im.resize((320,180)),dtype=np.float32),titles)

def near(a,b):return abs(a[1]-b[1])<.018 and abs(a[2]-b[2])<.022
def price(s):
    m=re.fullmatch(r'买 (.+) \((\d+)\)',s)
    return int(m[2]) if m else None
def identify(before,after,labels):
    g,slots,pic=before[:3];g2,rest,img=after[:3]
    if g is None or g2 is None or g2>=g:return
    cost=g-g2
    ids=[i for i,s in enumerate(labels) if price(s)==cost]
    if len(before)>3 and len(after)>3:
        changes=[]
        for i in ids:
            name=_cards.get(labels[i].split()[1]+'.title')
            for a in before[3]:
                if a[0]==name and any(near(a,b) and b[0]!=name for b in after[3]):changes.append(i)
        if len(changes)==1:return changes[0]
    if len(ids)!=1 or '删牌' in labels[ids[0]]:return
    # A second purchase between samples could mimic a single price.
    costs=[price(s) for s in labels if price(s) and price(s)<cost]
    totals={0}
    for v in costs:totals|={n+v for n in totals if n+v<=cost}
    if cost in totals:return
    missing=[a for a in slots if not any(a[0]==b[0] and near(a,b) for b in rest)]
    candidates=[a for a in slots if a[0]==cost]
    if len(slots)<4 or len(candidates)!=1 or len(slots)-len(missing)<3:return
    _,x,y=candidates[0]
    x=int(x*320);y=int(y*180)
    patch=np.abs(pic-img)[max(0,y-17):y-3,max(0,x-7):min(320,x+8)]
    if patch.size and patch.mean()>15 and (candidates[0] in missing or any(near(candidates[0],b) for b in rest)):return ids[0]

class Watch:
    def __init__(self):
        self.pool=ThreadPoolExecutor(1);self.future=None;self.key=None;self.next=0
        self.status=''
    def poll(self,key,gold,labels):
        if key!=self.key:
            self.key=key;self.base=None;self.last=None;self.status='等待店内画面'
        if self.future and self.future.done():
            fut=self.future;self.future=None
            if self.tag==key:
                try:obs=fut.result()
                except Exception as e:
                    self.status='画面不可读 '+str(e)[:30];self.last=None;self.next=time.monotonic()+4;return
                if obs[0]==gold and len(obs[1])>=4:
                    self.base=obs;self.last=None;self.status='已识别金币与货位'
                else:
                    i=identify(self.base,obs,labels) if self.base else None
                    if i is not None and self.last==i:
                        self.status='已识别购买';self.base=obs;self.last=None;return i
                    self.last=i
                    self.status='等待核对交易' if self.base else '等待金币与货位'
        if self.future is None and time.monotonic()>=self.next:
            self.tag=key;self.future=self.pool.submit(lambda:read(capture()));self.next=time.monotonic()+.45

def branch(labels,events,lines):
    from difflib import SequenceMatcher
    def clean(x):return re.sub(r'[^\u4e00-\u9fff]','',x)
    txt=clean(''.join(lines))
    prompts={k for k in ('升级','附魔','移除','变化') if any(k in s and '牌' in s and ('选择' in s or '选一' in s) and len(s)<20 for s in lines)}
    if labels==['HEAL','SMITH']:return 1 if prompts=={'升级'} else None
    if any(events.get(k+'.title') in lines for k in labels):return
    hits=[]
    for i,k in enumerate(labels):
        if k.endswith('.TOY_BOX') and len({s for s in lines if s.startswith('蜡制')})>=2:return i
        desc=events.get(k+'.description','')
        page=k.split('.pages.')[0]+'.pages.'+k.split('.')[-1]
        result=events.get(page+'.description','')
        if page==k.split('.options.')[0]:continue
        prompt=events.get(page+'.selectionScreenPrompt','')
        exact=prompt and any(s.strip('。！ ').replace('1','一')==prompt.strip('。！ ').replace('1','一') for s in lines)
        if exact or (len(prompts)==1 and next(iter(prompts)) in desc) or SequenceMatcher(None,clean(result),txt,autojunk=False).find_longest_match().size>=14:hits.append(i)
    if len(hits)==1:return hits[0]

class EventWatch(Watch):
    def poll(self,key,labels,events,hp=None):
        if key!=self.key:self.key=key;self.last=None
        if self.future and self.future.done():
            fut=self.future;self.future=None
            if self.tag==key:
                try:
                    lines=fut.result()
                    i=branch(labels,events,lines)
                    if hp and labels==['HEAL','SMITH'] and i is None:
                        for s in lines:
                            m=re.fullmatch(r'hud:(\d+)/(\d+)',s)
                            if m and int(m[2])==hp[1] and hp[0]<int(m[1])<=hp[1]:i=0
                except Exception:i=None
                if i is not None and (self.last==i or labels==['HEAL','SMITH']):return i
                self.last=i
        if self.future is None and time.monotonic()>=self.next:
            def scan():
                im=capture()
                if labels==['HEAL','SMITH']:
                    w,h=im.size
                    hud=read(im.crop((0,0,w//5,h//9)),True)
                    im=im.crop((w//4,int(h*.78),3*w//4,h))
                    return read(im,True)+['hud:'+s for s in hud]
                return read(im,True)
            self.tag=key;self.future=self.pool.submit(scan);self.next=time.monotonic()+.35

def locate(titles,boxes):
    norm=lambda s:re.sub(r'[^\w]','',s)
    positions={}
    for i,k in enumerate(titles):
        parts=re.split(r'(\{\w+\})',k)
        pattern=''.join((r'\d+' if p=='{Gold}' else r'\w{1,16}') if p.startswith('{') else re.escape(norm(p)) for p in parts)
        hits=[(x,y) for s,x,y in boxes if re.fullmatch(pattern,norm(s))]
        if len(hits)==1:positions[i]=hits[0]
        # Potion entries are emitted in the same order as the vertical options.
        if '{Rarity}' in k and len(hits)==titles.count(k)>1:
            order=sorted(hits,key=lambda p:p[1])
            if all(b[1]-a[1]>.055 and abs(b[0]-a[0])<.08 for a,b in zip(order,order[1:])):
                positions[i]=order[titles[:i].count(k)]
    return {i:p for i,p in positions.items() if list(positions.values()).count(p)==1}
def hit(positions,point):
    x,y=point
    near=[(abs(y-v)+.16*abs(x-u),i) for i,(u,v) in positions.items() if abs(x-u)<.26 and -.023<y-v<.052]
    near.sort()
    if near and (len(near)==1 or near[1][0]-near[0][0]>.018):return near[0][1]

def pack_positions(packs,boxes):
    # Only uniquely owned card names are evidence for a pack.
    out={}
    for s,x,y in boxes:
        ids=[i for i,names in enumerate(packs) if s in names]
        if len(ids)==1:out.setdefault(ids[0],[]).append((x,y))
    return out

def pack_hit(positions,point):
    x,y=point
    hits=[i for i,ps in positions.items() if any(abs(x-u)<.055 and -.02<y-v<.13 for u,v in ps)]
    return hits[0] if len(hits)==1 else None

class Buttons(Watch):
    def __init__(self):
        super().__init__();self.active=False;self.down=False;self.click=None
    def mouse(self):
        if not self.active:return
        import ctypes as c
        from ctypes import wintypes as w
        u=c.windll.user32
        u.GetForegroundWindow.restype=w.HWND
        h=u.GetForegroundWindow()
        title=c.create_unicode_buffer(128)
        u.GetWindowTextW(w.HWND(h),title,128)
        if title.value!='Slay the Spire 2':return
        down=bool(u.GetAsyncKeyState(1)&0x8000)
        if down and not self.down:
            rect=w.RECT();p=w.POINT()
            if u.GetWindowRect(w.HWND(h),c.byref(rect)) and u.GetCursorPos(c.byref(p)) and rect.right>rect.left and rect.bottom>rect.top:
                self.click=(time.monotonic(),((p.x-rect.left)/(rect.right-rect.left),(p.y-rect.top)/(rect.bottom-rect.top)))
        self.down=down
    def grid(self,key,labels,cal):
        from event_sync import grid_action
        if self.key!=key:
            self.key=key;self.click=None;self.base=None;self.pending=None;self.count=0
            self.tool=None
        self.active=True
        if self.click:
            when,pt=self.click;self.click=None
            tools=[s for s,(l,t,r,b) in cal['tools'].items() if l<=pt[0]<=r and t<=pt[1]<=b]
            if len(tools)==1:self.tool=tools[0];self.pending=None
            elif self.base is not None:
                idx=grid_action(labels,cal,pt,self.tool)
                if idx is not None:self.pending=(idx,when,pt);self.count=0
        if self.future and self.future.done():
            fut=self.future;self.future=None
            if self.tag==key:
                try:img=fut.result()
                except Exception:img=None
                if img is not None:
                    if self.pending and self.started>self.pending[1]:
                        idx,when,(x,y)=self.pending
                        if time.monotonic()-when>3:self.pending=None
                        else:
                            x=int(x*320);y=int(y*180)
                            diff=np.abs(img-self.base)[max(y-4,0):y+5,max(x-4,0):x+5]
                            self.count=self.count+1 if diff.size and diff.mean()>22 else 0
                            if self.count>=2:self.pending=None;return idx
                    elif not self.pending:self.base=img
        if self.future is None:
            self.tag=key;self.started=time.monotonic()
            self.future=self.pool.submit(lambda:np.asarray(capture().resize((320,180)),dtype=np.float32))
    def poll(self,key,titles,labels,events,removal=None,hp=None,packs=None):
        if self.key!=key:
            self.key=key;self.positions={};self.click=None;self.last=None;self.located=0;self.before=set()
        self.active=removal is None
        if self.future and self.future.done():
            fut=self.future;self.future=None
            if self.tag==key:
                try:boxes=fut.result()
                except Exception:boxes=[]
                lines=[x[0] for x in boxes]
                if removal is not None:
                    if any(re.search('选择.*牌.*移除',s) for s in lines):return removal
                else:
                    pos=pack_positions(packs,boxes) if packs else locate(titles,boxes);i=None
                    # Keep distinctive follow-up prompts for keyboard/fast selections.
                    if not pos and not self.click and not any(k.startswith('SLIPPERY_BRIDGE.') for k in labels):
                        unique=branch(labels,events,lines)
                        if unique is not None and (any(re.search(r'选择.*牌',s) for s in lines) or labels[unique].endswith('.TOY_BOX')):
                            i=unique
                    if pos and (not self.click or self.started<self.click[0] or time.monotonic()-self.click[0]>4):
                        self.positions=pos;self.located=self.started;self.before=set(lines)
                    fresh=self.click and 0<=self.click[0]-self.located<3 and self.click[0]<self.started and time.monotonic()-self.click[0]<4
                    if fresh and hp and not packs:
                        pointed=hit(self.positions,self.click[1])
                        if pointed is not None and labels[pointed].startswith('SLIPPERY_BRIDGE.') and '.options.HOLD_ON' in labels[pointed]:
                            for s,x,y in boxes:
                                m=re.fullmatch(r'(\d+)/(\d+)',s)
                                if m and x<.2 and y<.12 and int(m[2])==hp[1] and int(m[1])<hp[0]:i=pointed
                    if fresh and not pos:
                        pointed=pack_hit(self.positions,self.click[1]) if packs else hit(self.positions,self.click[1])
                        result=branch(labels,events,lines)
                        changed=len({x for x in set(lines)-self.before if len(x)>=3})>=2
                        loop=pointed is not None and labels[pointed].startswith('SLIPPERY_BRIDGE.') and '.options.HOLD_ON' in labels[pointed]
                        if not loop and pointed is not None and (result==pointed or (result is None and changed)):i=pointed
                    if i is not None and self.last==i:
                        self.click=None;self.last=None;return i
                    self.last=i
        if self.future is None:
            self.tag=key;self.started=time.monotonic()
            self.future=self.pool.submit(lambda:read(capture(),'boxes'))

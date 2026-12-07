"""First-room coach. Read-only log, explicit human confirmation of visible state."""
import json, re, os, time, sys
from pathlib import Path
import tkinter as tk
from coach import Coach,D,V
LOG=Path(os.environ['APPDATA'])/'SlayTheSpire2/logs/godot.log'
START=re.compile(r'Embarking on a singleplayer (\w+) run\. Ascension: (\d+) Seed: (\w+)')
PLAY=re.compile(r'Player 1 playing card (\w+) \((?:no target|targeting (.*?) \(index (\d+)\))\)')
names={}
for group in ['cards','monsters','relics','potions']:
    data=json.loads((D/f'game/res/localization/zhs/{group}.json').read_bytes())
    names.update({k[:-6]:v for k,v in data.items() if k.endswith('.title')})
    names.update({k[:-5]:v for k,v in data.items() if k.endswith('.name')})
vocab=(V/'engine/catalog/vocab.txt').read_text(encoding='utf8').splitlines()
def zh(s):
    return re.sub(r'[A-Z][A-Z_0-9]+',lambda m:names.get(m[0],m[0]),s.split('.options.')[-1])
def name(i):return zh(vocab[i].split('.')[-1])
def label(f,i):
    s=zh(f['labels'][i])
    t=f['state']['c'][i][2]
    if t and t[0]==2:
        for j,e in enumerate(f['state'].get('en',[])):
            if e['s']==t[3]:
                s+=f"（敌{j+1}，{e['hp']}血）"
    return s
def match(f,m):
    card,target,idx=m.groups()
    return [i for i,s in enumerate(f['labels']) if s.split(' → ')[0].rstrip('+')=='出 '+card and
            ((not target and ' → ' not in s) or (target and zh(s.split(' → ')[-1])==target))]
def summary(s):
    if not s['g'][8]:return '请核对下面的选项与游戏一致'
    hand='、'.join(name(c[0])+'+'*c[1] for c in s.get('hand',[]))
    enemies=' / '.join(f"{name(e['n'])} {e['hp']}血 {e['b']}挡" for e in s.get('en',[]))
    return f"生命 {s['pl']['hp']}   格挡 {s['pl']['b']}   能量 {s['g'][5]}\n{hand}\n{enemies}"
class App:
    def __init__(self,r,c,offset):
        self.r=r;self.c=c;self.pos=offset;self.q=[];self.combat=False;self.stop=False
        self.trace=D/f'live-{time.time_ns()}.jsonl'
        r.title('塔侧 SpireSide · 首战核对');r.attributes('-topmost',True)
        self.refresh();r.after(250,self.poll)
    def record(self,**kw):
        with self.trace.open('a',encoding='utf8') as out:out.write(json.dumps(dict(time=time.time(),**kw),ensure_ascii=False)+'\n')
    def clear(self,msg):
        for w in self.r.winfo_children():w.destroy()
        tk.Label(self.r,text=msg,wraplength=390).pack()
    def halt(self,msg='局面不符，建议已暂停'):
        self.stop=True;self.clear(msg);self.record(stopped=msg)
    def refresh(self):
        self.f=f=self.c.frame();s=f['state'];self.clear(summary(s))
        self.record(predicted=summary(s),choices=[label(f,i) for i in range(len(f['labels']))])
        if self.combat and not s['g'][8]:
            tk.Button(self.r,text='确认实机也已结束战斗',command=lambda:self.halt('已确认首战结束')).pack()
        else:
            self.combat |= bool(s['g'][8])
            hint=tk.StringVar(value='待核对')
            tk.Label(self.r,textvariable=hint,font=('Microsoft YaHei',13)).pack()
            def confirm():
                best=label(f,f['best']);hint.set('建议 '+best);self.record(confirmed=True,recommendation=best)
            tk.Button(self.r,text='画面一致，显示建议',command=confirm).pack()
            tk.Label(self.r,text='出牌由日志跟踪。其他动作在游戏完成后点对应按钮。').pack()
            for i,x in enumerate(f['labels']):
                if not x.startswith('出 '):
                    tk.Button(self.r,text=label(f,i),command=lambda i=i:self.step(i,'manual')).pack(fill='x')
        tk.Button(self.r,text='不一致，暂停',command=self.halt).pack()
    def step(self,i,source):
        try:
            self.record(actual=label(self.f,i),source=source)
            self.c.step(i);self.refresh()
        except Exception as ex:self.halt(str(ex))
    def poll(self):
        if self.stop:return
        try:
            if LOG.stat().st_size<self.pos:raise ValueError('日志重置')
            with LOG.open('rb') as fp:
                fp.seek(self.pos)
                for raw in fp:
                    if not raw.endswith(b'\n'):break
                    self.pos+=len(raw);line=raw.decode('utf8','replace')
                    if START.search(line):raise ValueError('新局已开始')
                    m=PLAY.search(line)
                    if m:self.q.append(m);self.record(log=m.groups())
            if self.q and not getattr(self,'waiting',False):
                m=self.q.pop(0);ids=match(self.f,m)
                if len(ids)==1:self.step(ids[0],'log')
                elif not ids:self.halt('无法匹配日志动作 '+m[0])
                else:
                    self.waiting=True;self.clear('请选择刚打出的牌和目标 '+m[0])
                    def choose(i):
                        self.waiting=False;self.step(i,'log+manual')
                    for i in ids:tk.Button(self.r,text=f'{i+1}. '+label(self.f,i),command=lambda i=i:choose(i)).pack()
                    tk.Button(self.r,text='暂停',command=self.halt).pack()
        except Exception as ex:self.halt(str(ex))
        self.r.after(250,self.poll)
if __name__=='__main__':
    raw=LOG.read_bytes();txt=raw.decode('utf8','replace')
    m=list(START.finditer(txt))[-1]
    if m[1]!='NECROBINDER' or PLAY.search(txt[m.end():]):raise SystemExit('请停在新局亡灵契约师的涅奥界面')
    c=Coach(m[3],int(m[2]))
    try:
        r=tk.Tk();app=App(r,c,len(raw));r.mainloop()
    finally:c.env.close()



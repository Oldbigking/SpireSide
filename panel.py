import tkinter as tk,json,time
from settings import DATA_ROOT
from pathlib import Path
D=DATA_ROOT
r=tk.Tk();r.title('塔侧 SpireSide · 自动跟随');r.attributes('-topmost',True)
t=tk.Label(r,font=('Microsoft YaHei',12),padx=10,pady=8);t.pack()
last=None
def poll():
    global last
    try:
        x=json.loads((D/'probe.out').read_text(encoding='utf8').splitlines()[-1])
        if b'Traceback' in (D/'probe.err').read_bytes():raise ValueError()
        if x!=last:
            last=x
            msg=x['summary']+'\n\n建议 '+x['suggest'] if '能量' in x['summary'] else '首战跟踪结束'
            t.config(text=msg+'\n画面不符请停下')
            with (D/'panel.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(dict(shown=time.time(),frame=x['time']))+'\n')
    except Exception:t.config(text='等待同步');last=None
    r.after(100,poll)
poll();r.mainloop()


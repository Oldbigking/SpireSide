import live, tkinter as tk
from pathlib import Path
import tempfile
with tempfile.TemporaryDirectory(dir=live.D) as td:
    live.LOG=Path(td)/'fake.log'
    live.LOG.touch()
    c=live.Coach('P9GU6USZKTQN',6)
    root=tk.Tk(); root.withdraw()
    try:
        a=live.App(root,c,0)
        a.trace.rename(Path(td)/'trace')
        a.trace=Path(td)/'trace'
        for key in ['PRECARIOUS_SHEARS','STRIKE_NECROBINDER','DEFEND_NECROBINDER','(3,1)']:
            a.step(next(i for i,x in enumerate(a.f['labels']) if key in x),'fixture')
        for line in (live.D/'past.txt').read_text(encoding='utf8').splitlines():
            if 'performing move' in line:
                a.step(a.f['labels'].index('结束回合'),'manual')
            else:
                with live.LOG.open('a',encoding='utf8') as fp:fp.write(line+'\n')
                a.poll()
                if getattr(a,'waiting',False):
                    next(w for w in root.winfo_children() if isinstance(w,tk.Button)).invoke()
            assert not a.stop
        assert a.combat and not a.f['state']['g'][8]
        with live.LOG.open('a') as fp:fp.write('Player 1 playing card INVALID (no target)\n')
        a.poll(); assert a.stop
        print('GUI log playback and mismatch halt passed')
    finally:root.destroy();c.env.close()


"""Independent live trace for the first room. Arguments seed ascension neow-key."""
from live import *
seed,asc,key=sys.argv[1:]
c=Coach(seed,int(asc))
def report(source):
    f=c.frame()
    print(json.dumps(dict(time=time.time(),source=source,summary=summary(f['state']),suggest=label(f,f['best'])),ensure_ascii=False),flush=True)
    return f
try:
    c.step(next(i for i,x in enumerate(c.o.labels) if x.endswith(key)))
    f=report(key)
    lines=LOG.read_text(encoding='utf8',errors='replace').splitlines()
    n=next(i+1 for i,x in enumerate(lines) if START.search(x) and seed in x)
    enemy=False;entered=False
    limit=time.monotonic()+1800
    while time.monotonic()<limit:
        lines=LOG.read_text(encoding='utf8',errors='replace').split('\n')[:-1]
        if len(lines)<n:raise ValueError('log rotated')
        for line in lines[n:]:
            n+=1
            v=re.search(r'MapVote .*coord: \((\d+), (\d+)\)',line)
            m=PLAY.search(line)
            if START.search(line):raise ValueError('new run')
            if v and not entered:
                i=next(i for i,x in enumerate(f['labels']) if f'({v[1]},{v[2]})' in x)
                entered=True
            elif m:
                ids=match(f,m)
                if len(set(label(f,i) for i in ids))!=1:raise ValueError('ambiguous or unknown '+m[0])
                i=ids[0];enemy=False
            elif 'performing move' in line and not enemy:
                i=f['labels'].index('结束回合');enemy=True
            else:continue
            s=label(f,i);c.step(i);f=report(s)
            if entered and not f['state']['g'][8]:sys.exit(0)
        time.sleep(.25)
finally:c.env.close()

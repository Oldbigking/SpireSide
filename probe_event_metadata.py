"""No client, capture, live log or player save access."""
from coach import Coach,D,json
import random
from pathlib import Path
r=random.Random(20261206)
rows=[];runs=[]
c=Coach('AUDIT000',6)
try:
 for n in range(6):
    seed=f'AUDIT{n:03d}'
    from coach import engine
    c.env._proc.send(dict(op='reset',mode='run',character='NECROBINDER',ascension=6,seed=seed,obs_format=28,labels=True,route_summary=True))
    c.o=engine.parse(c.env._proc.recv())
    for k in range(500):
        if c.o.done or not c.o.labels:break
        labels=c.o.labels;kind=int(c.o.header[1])
        unknown=[i for i,s in enumerate(labels) if s.endswith('Unknown')]
        i=r.choice(unknown) if unknown else r.randrange(len(labels)) if kind in [4,6,10] else c.frame()['best']
        if kind==6 and labels[0].startswith(("THE_FUTURE_OF_POTIONS","RANWID")):
            from follow import title
            from event_sync import checkpoint,player,by_inventory
            f=c.frame();titles=[title(f,j) for j in range(len(labels))]
            print(titles,flush=True)
            if labels[0].startswith("THE_FUTURE"):
                assert len(set(titles))==len(labels)
                for j in range(len(labels)):
                    with checkpoint(c,9):
                        c.step(j);expected=player(c)
                    resolved=by_inventory(c,range(len(labels)),expected,"potions")
                    assert resolved==j,(expected["potions"],j,resolved)
                    print("verified potion",j,flush=True)
        c.step(i)
        if kind in [4,6,10]:
            rows.append(dict(seed=seed,step=k,kind=kind,labels=labels,chosen=i,next_kind=int(c.o.header[1]),next_labels=c.o.labels,button_watch=all('.pages.' in s for s in labels)))
    runs.append(dict(seed=seed,steps=k+1,done=c.o.done))
    (D/'event-v2-probe.json').write_text(json.dumps(dict(runs=runs,rows=rows),ensure_ascii=False,indent=2),encoding='utf8')
finally:c.env.close()



from follow import *
import shutil
c=Coach('3G9LMH97TE1J',10,'SILENT')
p=D/'five/SILENT-3G9LMH97TE1J.jsonl'
rows=list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
start=next(i-1 for i,r in enumerate(rows) if r['raw']=='拿 SHADOWMELD')
print([r['raw'] for r in rows[start:start+5]])
def perform(r,i):
    r['i']=i;r['raw']=c.o.labels[i];c.step(i)
for r in rows[:start]:c.step(r['i'])
new=rows[:start]
for card in ['DASH','SHADOWMELD']:
    for j,s in enumerate(c.o.labels):
        if s!='领 卡牌奖励':continue
        c.env.snapshot(4);c.step(j);ok='拿 '+card in c.o.labels;c.o=c.env.restore(4);c.env.drop(4)
        if ok:break
    assert ok
    for i in [j,None]:
        if i is None:i=c.o.labels.index('拿 '+card)
        r=dict(rows[-1],source='reward log recovery');perform(r,i);r['actual']=r['raw'];new.append(r)
shutil.copy2(p,p.with_suffix('.elite2'));p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in new),encoding='utf8')
c.env.close()

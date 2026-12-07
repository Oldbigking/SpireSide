from follow import *
import shutil
c=Coach('3G9LMH97TE1J',10,'SILENT')
p=D/'five/SILENT-3G9LMH97TE1J.jsonl'
rows=list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
start=next(i-1 for i,r in enumerate(rows) if r['raw']=='拿 WELL_LAID_PLANS')
print([r['raw'] for r in rows[start:start+5]])
def perform(r,i):
    r['i']=i;r['raw']=c.o.labels[i];c.step(i)
for n,r in enumerate(rows):
    if n<start:c.step(r['i']);continue
    if n==start:
        ids=[j for j,x in enumerate(c.o.labels) if x=='领 卡牌奖励']
        for j in ids:
            c.env.snapshot(4);c.step(j);valid='拿 FLICK_FLACK' in c.o.labels;c.o=c.env.restore(4);c.env.drop(4)
            if valid:break
        assert valid
        perform(r,j);continue
    want={start+1:'拿 FLICK_FLACK',start+3:'拿 WELL_LAID_PLANS'}.get(n,r['raw'])
    i=r['i'] if r['i']<len(c.o.labels) and c.o.labels[r['i']]==want else c.o.labels.index(want)
    perform(r,i)
f=c.frame();print(summary(f['state']))
if '出 FLICK_FLACK' in c.o.labels:
    r=dict(rows[-1],source='client log recovery',actual='出 FLICK_FLACK')
    perform(r,c.o.labels.index('出 FLICK_FLACK'));rows.append(r)
shutil.copy2(p,p.with_suffix('.pre-repair'));p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
c.env.close()

from live import *
seed='GBWVA0JGWX02'
def restore():
    c=Coach(seed,6)
    rows=[json.loads(s) for s in (D/'probe.out').read_text(encoding='utf8').splitlines() if s.startswith('{')]
    for row in rows:
        f=c.frame()
        i=next(i for i in range(len(f['labels'])) if label(f,i)==row['source'] or f['labels'][i].endswith(row['source']))
        c.step(i)
        assert summary(c.frame()['state'])==row['summary']
    for key in ['SWIFT_POTION','卡牌奖励']:
        c.step(next(i for i,s in enumerate(c.o.labels) if key in s))
    return c
if __name__=='__main__':
    c=restore();f=c.frame();print(f['labels'],list(map(zh,f['labels'])),f['best']);c.env.close()

from live import *
c=Coach('TEST0001',6)
try:
    while not c.frame()['state']['g'][8]: c.step(c.frame()['best'])
    f=c.frame()
    before={e['s']:e['hp'] for e in f['state']['en']}
    assert len(before)==2
    t=max(before)
    m=PLAY.search(f'Player 1 playing card STRIKE_NECROBINDER (targeting 噬尸蛞蝓 (index {t}))')
    i=next(i for i in match(f,m) if f['targets'][i]==m[3])
    c.step(i)
    after={e['s']:e['hp'] for e in c.frame()['state']['en']}
    assert after[t]<before[t] and all(after[k]==before[k] for k in before if k!=t)
    print(before,after)
finally:c.env.close()

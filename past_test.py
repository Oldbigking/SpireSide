from live import *
c=Coach('P9GU6USZKTQN',6)
try:
    for key in ['PRECARIOUS_SHEARS','STRIKE_NECROBINDER','DEFEND_NECROBINDER','(3,1)']:
        f=c.frame()
        print(f['labels'])
        c.step(next(i for i,x in enumerate(f['labels']) if key in x))
    for line in (D/'past.txt').read_text(encoding='utf8').splitlines():
        f=c.frame()
        m=PLAY.search(line)
        i=match(f,m)[0] if m else f['labels'].index('结束回合')
        print(summary(f['state']), '建议',label(f,f['best']),'实际',label(f,i))
        c.step(i)
    assert not c.frame()['state']['g'][8]
    print('首战结束',c.frame()['labels'])
finally:c.env.close()


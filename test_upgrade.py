from follow import *
c=restore()
try:
 for row in map(json.loads,journal.read_text(encoding='utf8').splitlines()):
    if row['source']=='manual' and '80血' in str(row['actual']):break
    if row['i'] is not None:c.step(row['i'])
 f=c.frame();ids=[i for i,s in enumerate(f['labels']) if 'STRIKE' in s]
 result=outcomes(c,ids)
 assert title(f,distinguish(result,["70/127"])).startswith("出 打击+")
 assert not title(f,distinguish(result,["73/127"])).startswith("出 打击+")
 assert distinguish(result,[]) is None
 print(c.env.snapshot())
 for i in ids:
    c.o=c.env.restore()
    c.step(i);print(f['state']['c'][i][1],summary(c.frame()['state']))
finally:c.env.close()


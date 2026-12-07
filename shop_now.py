from follow import *
c=restore()
try:
 for row in map(json.loads,journal.read_text(encoding='utf8').splitlines()):
    if row['i'] is not None:c.step(row['i'])
 f=c.frame();print(f['state']['g'],title(f,f['best']),flush=True)
 c.step(f['best']);f=c.frame();print(title(f,f['best']),flush=True)
finally:c.env.close()

from follow import *
c=restore()
for row in map(json.loads,journal.read_text(encoding='utf8').splitlines()):
 if row['source']=='manual' and row['actual']=='锻造':
    print(c.o.labels,[vocab[k[0]] for k in c.frame()['state']['rel']])
 if row['i'] is not None:c.step(row['i'])
c.env.close()


from follow import *
c=restore();rows=list(map(json.loads,journal.read_text(encoding='utf8').splitlines()))
try:
 for n,row in enumerate(rows):
    i=row['i']
    if i is None:continue
    if n>=537:
        f=dict(labels=c.o.labels,state=describe(c.o,0,np.zeros(c.o.num_actions)))
        labels=[title(f,j) for j in range(len(c.o.labels))]
        if n==537:i=max(j for j,x in enumerate(labels) if x=='选 防御')
        elif i>=len(labels) or labels[i]!=row['actual']:
            if row['actual'] not in labels:
                norm=lambda s:re.sub(r'，\d+血','',s.replace('+',''))
                opts=[x for x in labels if norm(x)==norm(row['actual'])]
                if not opts:print('mismatch',n,row['actual'],labels,flush=True);break
                row['previous_label']=row['actual'];row['actual']=opts[0]
            i=labels.index(row['actual'])
        row['i']=i
    c.step(i)
 else:
    f=c.frame();print(summary(f['state']),title(f,f['best']),flush=True)
    (D/'corrected.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8')
finally:c.env.close()


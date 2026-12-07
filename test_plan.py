from follow import *
c=restore()
try:
 for row in map(json.loads,journal.read_text(encoding='utf8').splitlines()):
    if row['actual'] in ('买 违逆 (48)','领 遗物 打击木偶') if 'actual' in row else False:
        orig=c.o.labels
        print(plan(c,c.frame()),flush=True)
        print(c.env.snapshot(7))
        c.step(c.frame()['best'])
        c.o=c.env.restore(7)
        assert orig==c.o.labels
        if row["actual"]=="领 遗物 打击木偶":break
    if row['i'] is not None:c.step(row['i'])
finally:c.env.close()


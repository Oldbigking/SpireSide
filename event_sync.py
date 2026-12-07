"""Offline-safe event reconciliation. No client I/O here."""
from collections import Counter
from contextlib import contextmanager
import json,re,os,time

def chosen(line):
    m=re.search(r'Player 1 chose cards \[([^\]]*)\]',line)
    if not m:return None
    if not m[1].strip():return ()
    parts=tuple(s.strip().removeprefix('CARD.') for s in m[1].split(','))
    return parts if all(re.fullmatch(r'[A-Z0-9_]+',s) for s in parts) else None

def bundle(labels,cards):
    matches=[i for i,s in enumerate(labels) if s.startswith('卡包 ') and Counter(s[3:].split('+'))==Counter(cards)]
    return matches[0] if len(matches)==1 else None

@contextmanager
def checkpoint(c,slot=6):
    c.env.snapshot(slot)
    def reset():c.o=c.env.restore(slot)
    try:yield reset
    finally:
        reset();c.env.drop(slot)

def inventory(player,field):
    if field not in player:return None
    if field=='potions':return sorted((p['slot_index'],p['id']) for p in player[field])
    return [(p['id'],p.get('current_upgrade_level',0),p.get('floor_added_to_deck'),p.get('enchantment')) for p in player[field]]

def player(c):
    c.env._proc.send({'op':'save'})
    obj=json.loads(c.env._proc.recv())['save']
    if isinstance(obj,str):obj=json.loads(obj)
    return obj['players'][0]

def by_inventory(c,ids,expected,field):
    target=inventory(expected,field)
    if target is None or not ids:return
    matches=[]
    with checkpoint(c) as reset:
        for i in ids:
            reset();c.step(i)
            if inventory(player(c),field)==target:matches.append(i)
    if len(matches)==1:return matches[0]

def selection_path(c,cards,expected=None,limit=64,exists=False):
    """Find the entire ordered sequence before committing any action."""
    labels=c.o.labels
    if any(x.startswith('卡包 ') for x in labels):
        i=bundle(labels,cards)
        return [i] if i is not None else None
    if not cards:
        for s in ('取消','确认'):
            if labels.count(s)==1:return [labels.index(s)]
        return
    paths=[[]]
    with checkpoint(c) as reset:
        def replay(path):
            reset()
            for i in path:c.step(i)
        for card in cards:
            nxt=[]
            for path in paths:
                replay(path)
                nxt.extend(path+[i] for i,s in enumerate(c.o.labels) if s=='选 '+card)
                if len(nxt)>limit:
                    if exists:return True  # conservatively keep this parent possible
                    return
            paths=nxt
        results=[]
        for path in paths:
            replay(path)
            if '确认' in c.o.labels:
                i=c.o.labels.index('确认');path=path+[i];c.step(i)
            if len(paths)>1 and expected is not None and inventory(expected,'deck') is not None:
                if inventory(player(c),'deck')!=inventory(expected,'deck'):continue
            if exists:return True
            results.append(path)
        if len(results)==1:return results[0]

def parent_for_selection(c,cards):
    """An already logged popup selection can identify its parent event."""
    if not cards or int(c.o.header[1])!=6:return
    hits=[]
    with checkpoint(c,5) as reset:
        for i in range(len(c.o.labels)):
            reset();c.step(i)
            if int(c.o.header[1])==4 and bundle(c.o.labels,cards) is not None:hits.append(i)
            if int(c.o.header[1])==2:
                pool=Counter(x[2:] for x in c.o.labels if x.startswith('选 '))
                if not Counter(cards)-pool and selection_path(c,cards,exists=True):hits.append(i)
    if len(hits)==1:return hits[0]

def rewind(rows,cursor,seed,save):
    """Room-entry log prefix only. No rollback without a matching seed and room."""
    if save.get('rng',{}).get('seed')!=seed or save.get('pre_finished_room'):return
    coords=save.get('visited_map_coords',[])
    if not coords:return
    coord=coords[-1]
    x=coord.get('col',coord.get('x'));y=coord.get('row',coord.get('y'))
    for n in range(len(rows)-1,-1,-1):
        m=re.search(r'MapVote .*coord: \((\d+), (\d+)\)',rows[n].get('source',''))
        if m:
            if (int(m[1]),int(m[2]))!=(x,y):return
            if rows[n].get('act') is not None and rows[n]['act']!=save.get('current_act_index'):return
            return rows[:n+1]+[dict(i=None,cursor=cursor,source='verified room reload',enemy=False)]

def replace_journal(path,rows):
    import shutil
    if path.exists():shutil.copy2(path,path.with_suffix(f'.{time.time_ns()}.bak'))
    tmp=path.with_suffix('.rewind.tmp')
    tmp.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    os.replace(tmp,path)

def grid_action(labels,calibration,point,tool):
    if tool not in ('小','大'):return
    l,t,r,b=calibration['board'];cols,rows=calibration['size'];x,y=point
    if not (0<=l<=x<r<=1 and 0<=t<=y<b<=1 and cols>0 and rows>0):return
    key=f'{tool} ({int((x-l)*cols/(r-l))},{int((y-t)*rows/(b-t))})'
    if labels.count(key)==1:return labels.index(key)

def validate_grid(cal):
    cols,rows=cal['size']
    if not all(type(n) is int and 1<=n<=32 for n in (cols,rows)):raise ValueError()
    rects=[cal['board'],cal['tools']['小'],cal['tools']['大']]
    for j,(l,t,r,b) in enumerate(rects):
        if not (0<=l<r<=1 and 0<=t<b<=1):raise ValueError()
        if any(max(l,x)<min(r,z) and max(t,y)<min(b,w) for x,y,z,w in rects[:j]):raise ValueError()
    return cal

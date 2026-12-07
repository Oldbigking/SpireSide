"""Offline provenance check of committed live-pilot actions. No client input."""
import hashlib
import json
import sys
from pathlib import Path
from collections import Counter
from follow import Coach, D, title, summary
from coach import WEIGHTS,engine
from urllib.request import urlopen, Request
from concurrent.futures import ThreadPoolExecutor

path=D/'five'
campaign=json.loads((path/'campaign.json').read_bytes())
runs=[(r['role'],r['seed'],r['asc']) for r in campaign['attempts']]
if campaign.get('active'):
    role,seed=campaign['active']
    status=json.loads((path/'status.json').read_bytes())
    if not any(run[1]==seed for run in runs):
        runs.append((role,seed,int(status['asc'])))
def digest(role):
    tag,name=WEIGHTS[role].split('/')
    req=Request('https://api.github.com/repos/hmty-CHEN/AlphaDefect-Public/releases/tags/'+tag,headers={'User-Agent':'AlphaDefect-local-verification'})
    rel=json.load(urlopen(req,timeout=20))
    expected=next(a['digest'] for a in rel['assets'] if a['name']==name)
    with (D/'weights'/tag/name).open('rb') as f:actual='sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
    return role,dict(file=name,official=expected,local=actual,match=actual==expected)
def audit(role,seed,asc):
    file=path/f'{role}-{seed}.jsonl'
    rows=list(map(json.loads,file.read_text(encoding='utf8').splitlines()))
    stats=Counter()
    examples=[]
    coach=Coach(seed,asc,role,'room-engine')
    try:
        for r in rows:
            if 'observed_win_hp' in r:
                coach.env._proc.send(dict(op='resolve',hp=r['observed_win_hp'],labels=True));coach.o=engine.parse(coach.env._proc.recv())
                stats['observed_win_resync']+=1;continue
            idx=r['i']
            assert coach.o.labels[idx]==r['raw'],(r['floor'],r['raw'])
            frame=coach.frame()
            stats['decisions']+=1
            stats['suggestion_text_reproduced']+=title(frame,frame['best'])==r['suggest']
            stats['different_index']+=idx!=frame['best']
            stats['different_display_text']+=r['actual']!=r['suggest']
            if r['source'].startswith('Player 1 playing card'):
                stats['client_card_log']+=1
                stats['client_card_log_different_text']+=r['actual']!=r['suggest']
            if r['actual']!=r['suggest'] and len(examples)<4:
                examples.append({k:r[k] for k in ('floor','suggest','actual','source')})
            if r.get('room_player'):
                coach.env._proc.send(dict(op='room_player',player=r['room_player']));coach.env._proc.recv();stats['room_resync']+=1
            coach.step(idx)
            if r.get('observed_reward'):
                coach.env._proc.send(dict(op='observed_reward',card='CARD.'+r['observed_reward']));coach.env._proc.recv();stats['reward_resync']+=1
    except Exception as e:
        stats['incomplete']=1;examples.append(dict(error=repr(e)))
    finally:
        view=None if coach.o.done else coach.frame()
        last_state=None if view is None else dict(summary=summary(view['state']),best=title(view,view['best']))
        coach.env.close()
    return dict(role=role,seed=seed,asc=asc,counts=stats,examples=examples,last_state=last_state)
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:weights=dict(pool.map(digest,WEIGHTS))
    output=dict(weights=weights,runs=[])
    for run in runs:
        a=audit(*run);output['runs'].append(a)
        (path/'decision-audit.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf8')
        print(a['seed'],a['counts'],flush=True)

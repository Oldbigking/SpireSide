"""Restore the action journal without sending input to the game."""
import json
from coach import Coach, engine
from follow import D, LOG, START

def restore():
    ledger=json.loads((D/'five/campaign.json').read_bytes())
    role, asc, seed=list(START.finditer(LOG.read_text(encoding='utf8',errors='replace')))[-1].groups()
    if ledger['active']!=[role,seed]:
        raise RuntimeError('Game and campaign run identities disagree')
    c=Coach(seed,int(asc),role,'room-engine')
    file=D/'five'/f'{role}-{seed}.jsonl'
    for row in map(json.loads,file.read_text(encoding='utf8').splitlines() if file.exists() else []):
        if 'observed_win_hp' in row:
            c.env._proc.send(dict(op='resolve',hp=row['observed_win_hp'],labels=True))
            c.o=engine.parse(c.env._proc.recv())
            continue
        if c.o.labels[row['i']]!=row['raw']:
            raise RuntimeError('Journal replay mismatch')
        if row.get('room_player'):
            c.env._proc.send(dict(op='room_player',player=row['room_player']))
            c.env._proc.recv()
        c.step(row['i'])
        if row.get('observed_reward'):
            c.env._proc.send(dict(op='observed_reward',card='CARD.'+row['observed_reward']))
            c.env._proc.recv()
    return c,file,role,asc,seed

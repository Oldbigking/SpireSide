from settings import DATA_ROOT
from pathlib import Path
import json,os,re,statistics
D=DATA_ROOT
def read(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines() if s.startswith('{')]
x=read(D/'probe.out')[1:]
shown={a['frame']:a['shown'] for a in read(D/'panel.jsonl')}
seed='GBWVA0JGWX02'
log=(Path(os.environ['APPDATA'])/'SlayTheSpire2/logs/godot.log').read_text(encoding='utf8').split('Seed: '+seed)[-1].split('gold from reward')[0].split('Creating NCombatRoom with mode=ActiveCombat')[1]
raw=re.findall(r'Player 1 playing card (\w+).*|Monster (\w+) performing move .*',log)
names=json.loads((D/'game/res/localization/zhs/cards.json').read_bytes())
expected=['出 '+names[k+'.title'] if k else '结束回合' for k,_ in raw]
actual=[a['source'].split(' → ')[0] for a in x[1:]]
assert expected==actual,(expected,actual)
assert '能量' not in x[-1]['summary']
rows=['回合\t操作前预测\t模型建议\t实际动作\t自动窗口更新时刻']
turn=1;diff=0
for a,b in zip(x,x[1:]):
    rows.append('\t'.join([str(turn),a['summary'].replace('\n',' / '),a['suggest'],b['source'],str(shown.get(a['time'],''))]))
    diff+=a['suggest']!=b['source']
    turn+=b['source']=='结束回合'
(D/(seed+'.tsv')).write_text('\n'.join(rows),encoding='utf-8-sig')
print(turn,len(actual),sum(bool(k) for k,_ in raw),diff,sum('→' in a['source'] for a in x[1:]),sum(a['time'] in shown for a in x[:-1]))

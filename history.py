from pathlib import Path
import json,os,re
class History:
    def __init__(self,seed):
        self.seed=seed;self.path=None;self.stamp=None;self.floors={};self.save={}
    def read(self):
        paths=[self.path] if self.path else (Path(os.environ['APPDATA'])/'SlayTheSpire2/steam').glob('*/profile*/saves/current_run.save')
        for p in paths:
            try:
                stamp=p.stat().st_mtime_ns
                if self.stamp==stamp:return self.floors
                obj=json.loads(p.read_bytes())
                if obj['rng']['seed']!=self.seed:continue
                self.save=obj
                rooms=[h for act in obj['map_point_history'] for h in act]
                self.floors=dict(enumerate(rooms,1));self.path=p;self.stamp=stamp
                return self.floors
            except (OSError,ValueError,KeyError,TypeError):pass
        self.save={};self.stamp=None
        return {}
    def settled(self,floor):
        if self.save and floor==len(self.floors):
            return self.save['players'][0]
def infer(f,history,used):
    floor=f['state']['g'][1]
    h=history.get(floor)
    if not h:return
    stats=h['player_stats'][0];labels=f['labels']
    if labels and all(x.startswith('卡包 ') for x in labels):
        from event_sync import bundle
        return bundle(labels,[x['id'].split('.')[-1] for x in stats.get('cards_gained',[])])
    if 'Skip' in labels:
        offered={x[2:].rstrip('+') for x in labels if x.startswith('拿 ')}
        records=stats.get('card_choices',[])
        declined={x['card']['id'].split('.')[-1] for x in records if x.get('was_picked') is False}
        picked={x['card']['id'].split('.')[-1] for x in records if x.get('was_picked')}
        if offered and offered<=declined and not offered & picked:return labels.index('Skip')
    for a in stats.get('ancient_choice',[]):
        if a.get('was_chosen'):
            k=a.get('TextKey') or a.get('text_key')
            ids=[i for i,x in enumerate(labels) if k and x.endswith('.options.'+k) and x not in used]
            if len(ids)==1:return ids[0]
    for k in stats.get('rest_site_choices',[]):
        if k in labels and k not in used:return labels.index(k)
    if any(r['room_type']=='treasure' for r in h['rooms']):
        for obj in stats.get('relic_choices',[]):
            if obj['was_picked']:
                ids=[i for i,x in enumerate(labels) if obj['choice'].split('.')[-1] in x and x not in used]
                if len(ids)==1:return ids[0]
    choices=[e['title']['key'].removesuffix('.title') for e in stats.get('event_choices',[]) if isinstance(e.get('title'),dict) and 'key' in e['title']]
    applied=[x for x in used if x in choices]
    if applied==choices[:len(applied)] and len(applied)<len(choices):
        k=choices[len(applied)]
        if labels.count(k)==1:return labels.index(k)
    if not any(r['room_type']=='shop' for r in h['rooms']) or not any(x.startswith('买 ') for x in labels):return
    spent=stats['gold_spent']
    def price(x):
        m=re.search(r'\((\d+)\)$',x)
        return int(m[1]) if m else 0
    buys=[x for x in used if x.startswith('买 ')]
    remain=spent-sum(map(price,buys))
    if remain==0 and '离开' in labels:return labels.index('离开')
    cards=[x['id'].split('.')[-1] for x in stats.get('cards_gained',[])]
    for x in buys:
        k=x.split()[1]
        if k in cards:cards.remove(k)
    if len(cards)==1 and remain>0:
        ids=[i for i,x in enumerate(labels) if x.startswith('买 '+cards[0]+' ') and price(x)==remain]
        if len(ids)==1:return ids[0]

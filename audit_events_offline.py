"""Static inventory and synthetic parser tests, never instantiates Follow."""
import json,re,collections
from pathlib import Path
from shopvision import branch,locate,hit
from history import infer
from follow import parse,events,D,V
catalog=json.loads((V/'engine/catalog/v0.114.0/catalog.json').read_bytes())
ids={x['key'][6:] for x in catalog['entities'] if x['category']=='EVENT'}
pages=collections.defaultdict(list)
for k in events:
    if re.fullmatch(r'[^.]+\.pages\.[^.]+\.options\.[^.]+\.title',k) and k.split('.')[0] in ids:
        pages[k.split('.options.')[0]].append(k[:-6])
data=[];collisions=[]
for page,labels in pages.items():
    titles=[events[k+'.title'] for k in labels]
    for i,k in enumerate(labels):
        end=k.split('.')[0]+'.pages.'+k.split('.')[-1]
        desc=events.get(end+'.description','')
        prompt=events.get(end+'.selectionScreenPrompt','')
        test=branch(labels,events,[desc]) if desc else None
        data.append(dict(key=k,event=events.get(k.split('.')[0]+'.title'),title=titles[i],dynamic='{' in titles[i],same_title=titles.count(titles[i])>1,result_text_exists=bool(desc),result_text_match=test==i,prompt=prompt))
    initial=events.get(page+'.description','')
    if initial and (i:=branch(labels,events,[initial])) is not None:collisions.append(labels[i])
checks={}
checks['single_card']=parse('Player 1 chose cards [DEFY]')[0]
checks['multi_card']=parse('Player 1 chose cards [DEFY,REAP]')[0]
checks['empty']=parse('Player 1 chose cards []')[0]
checks['reload']=parse('Continuing Standard run with character: CHARACTER.NECROBINDER')
checks['dynamic_title']=locate(['接受这颗{Relic}'],[('接受这颗宝石',.6,.4)])
checks['duplicate_titles']=locate(['同意','同意'],[('同意',.6,.4),('同意',.6,.6)])
checks['stale_click_if_ocr_titles_missing']=hit({0:(.6,.4),1:(.6,.6)},(.6,.4))
checks['partial_history']=infer(dict(state=dict(g=[0,1]),labels=['X.pages.B.options.YES']),{1:dict(rooms=[],player_stats=[dict(event_choices=[dict(title=dict(key='X.pages.A.options.NO.title')),dict(title=dict(key='X.pages.B.options.YES.title'))])])},[])
summary=dict(catalog=len(ids),localized_ids=len({k.split('.')[0] for k in pages}),pages=len(pages),options=len(data),dynamic=sum(x['dynamic'] for x in data),duplicate=sum(x['same_title'] for x in data),result_exists=sum(x['result_text_exists'] for x in data),result_match=sum(x['result_text_match'] for x in data),initial_only_false_matches=collisions,checks=checks)
(D/'offline-event-audit.json').write_text(json.dumps(dict(summary=summary,options=data),ensure_ascii=False,indent=2),encoding='utf8')
print(summary)
print([(x['event'],x['title']) for x in data if x['dynamic']][:5])

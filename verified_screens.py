"""Visible reward candidates and matching client receipts."""
import re
from collections import Counter
from follow import title,zh
from shopvision import capture,read
from coach import D
import json
ARCHITECT_BUTTONS={v for k,v in json.loads((D/'game/res/localization/zhs/ancients.json').read_bytes()).items() if k.startswith('THE_ARCHITECT.talk.') and k.endswith('.next')}|{'继续'}
POTIONS=json.loads((D/'game/res/localization/zhs/potions.json').read_bytes())

def potion_description(ident,words):
    desc=re.sub(r'\[/?\w+\]','',POTIONS.get(ident+'.description','')).replace('\n','')
    pattern=re.escape(re.sub(r'\{\w+\}','#',desc)).replace(r'\#',r'\d+')
    return len(desc)>=12 and re.search(pattern,''.join(t for t,_,_ in words)) is not None

def compact(s):
    return ''.join(s.split())

def screen():
    return [(compact(t),round(x*800),round(y*450)) for t,x,y in read(capture(),'boxes')]

def auto_gold(f,bs):
    if f['state']['d']!=5 or not any('搜刮' in t for t,x,y in bs):return
    items=[(int(m[1]),x,y) for t,x,y in bs if 300<x<485 and 145<y<315 and (m:=re.fullmatch(r'(\d+)金币',t))]
    if len(items)!=1:return
    amount,x,y=items[0]
    im=capture();w,h=im.size
    values=[int(t) for t,a,b in read(im.crop((.184*w,0,.247*w,.095*h)),'boxes') if t.isdecimal()]
    if len(values)==1 and values[0]+amount==f['state']['g'][4]:
        return (x,y),dict(type='auto_gold',amount=amount)

def choose(f,bs,declined=False,skipped_rows=()):
    kind=f['state']['d'];i=f['best'];raw=f['labels'][i]
    if kind in (9,11):
        from verified_map import map_action
        if any('搜刮' in t for t,x,y in bs):
            from follow import name,vocab
            from verified_map import active_save
            data=active_save()
            old={r['id'] for r in data['players'][0]['relics']} if data else set()
            hits=[(x,y,vocab[r[0]].split('.')[-1]) for r in f['state']['rel'] if vocab[r[0]] not in old for t,x,y in bs if t==name(r[0]) and 305<x<490 and 145<y<315]
            if data and len(hits)==1:
                x,y,ident=hits[0];return (x,y),dict(type='auto_relic',id=ident)
        cont=[(x,y) for t,x,y in bs if t=='继续' and ((380<x<620 and 185<y<390) or (195<x<265 and 398<y<440) or (62<x<112 and 372<y<404))]
        if len(cont)==1 and not any(t=='图例' for t,x,y in bs):
            return cont[0],dict(type='ack_event')
        import gameio as ui
        from PIL import Image
        import numpy as np
        ref=ui.D/'treasure-closed.png'
        if any(t in ('里面有什么？','里面有什么?') for t,x,y in bs):
            from verified_map import active_save

            from follow import vocab
            from pilot_image import crop_words
            import time
            data=active_save()
            if not data:return
            if kind==9:
                if raw=='跳过':
                    skip=[(x,y) for t,x,y in bs if t=='跳过' and 600<x<770 and 290<y<385]
                    if len(skip)==1:return skip[0],dict(type='skip_treasure')
                if raw.startswith('拿 ') and sum(l.startswith('拿 ') for l in f['labels'])==1:
                    ident=raw.split()[1];ui.send(400,195);time.sleep(.5)
                    words=crop_words(capture(),(263,195,694,330))
                    if any(t==zh(ident) for t,x,y in words) or (ident=='PETRIFIED_TOAD' and '药水形状的石头' in ''.join(t for t,x,y in words)):
                        return (400,195),dict(type='treasure',id=ident)
                return
            old=Counter(r['id'] for r in data['players'][0]['relics'])
            new=Counter(vocab[r[0]] for r in f['state']['rel'])
            extra=list((new-old).elements())
            if old-new or len(extra)!=1:return
            ident=extra[0].split('.')[-1]
            ui.send(400,195);time.sleep(.45)
            if any(t==zh(ident) for t,x,y in crop_words(capture(),(265,201,598,300))):
                return (400,195),dict(type='auto_relic',id=ident)
        if ref.exists() and not any(80<y<406 for _,x,y in bs):
            from verified_map import active_save
            data=active_save()
            if data:
                coord=data['visited_map_coords'][-1]
                pts=data['acts'][data['current_act_index']]['saved_map']['points']
                from follow import LOG
                latest=LOG.read_text(encoding='utf8',errors='replace').rsplit('MapVote',1)[-1]
                if any(p['coord']==coord and (p['type']=='treasure' or p['type']=='unknown' and "Preloading 'Treasure Room' Complete" in latest) for p in pts):
                    alternate=ui.D/f"treasure-closed-act{data['current_act_index']+1}.png"
                    if alternate.exists():ref=alternate
                    with Image.open(ref) as tmp:before=np.asarray(tmp,dtype=float)
                    seen=np.asarray(ui.shot().crop((227,120,572,335)),dtype=float)
                    if np.abs(seen-before).mean()<9:return (400,245),dict(type='open_chest')
        advance=[(x,y) for t,x,y in bs if t=='前进' and 600<x<770 and 285<y<390]
        if len(advance)==1 and not any('搜刮' in t or '跳过' in t or t=='图例' for t,x,y in bs):
            return advance[0],dict(type='open_map')
        return map_action(f,bs)
    def unique(pattern,area):
        found=[(x,y) for t,x,y in bs if re.fullmatch(pattern,t) and area(x,y)]
        return found[0] if len(found)==1 else None
    panel=any('搜刮' in t for t,_,_ in bs)
    button=lambda x,y:550<x<780 and 280<y<405
    if kind==8:
        from pilot_image import crop_words
        im=capture()
        top=crop_words(im,(125,90,662,242))
        bottom=crop_words(im,(139,247,365,396))
        opened=sum(t in ('攻击','技能','能力') for t,x,y in top+bottom)>=2
        fake=any(label.startswith('买 FAKE_') for label in f['labels'])
        if not fake and raw=='离开':
            from follow import LOG
            log=LOG.read_text(encoding='utf8',errors='replace').rsplit('MapVote',1)[-1]
            fake=("images/relics/fake_" in log and sum(t.strip('@©').isdecimal() and 100<y<418 and 315<x<650 for t,x,y in bs)>=2)
        if fake and not any(t=='前进' and button(x,y) for t,x,y in bs):opened=True
        if raw=='离开' and opened:return (47,327),dict(type='close_shop')
        forward=unique('前进',button)
        if forward and not opened:
            if raw=='离开':return forward,dict(type='leave_shop')
            from follow import LOG
            last=LOG.read_text(encoding='utf8',errors='replace').rsplit('MapVote',1)[-1]
            if 'Merchant Room' in last or (raw.startswith('买 FAKE_') and 'images/relics/fake_' in last):
                return (545,268),dict(type='open_shop',fake=raw.startswith('买 FAKE_'))
        if raw.startswith('买 '):
            m=re.fullmatch(r'买 (\w+) \((\d+)\)',raw)
            if not m:return
            wanted=compact(zh(m[1]));cost=int(m[2])
            obj=f['state']['c'][i][1]
            if obj and obj[0]==4:wanted+='+'*obj[3]
            if not any(t==str(f['state']['g'][4]) for t,x,y in crop_words(im,(148,8,215,44))):return
            if fake and opened:
                import gameio as ui,time,unicodedata
                for x,y in [(429,115),(535,142),(374,230),(481,261),(615,223),(408,369)]:
                    price_words=crop_words(im,(x-31,y+19,x+26,y+48))
                    price_words+=crop_words(im,(x-18,y+22,x+22,y+50))
                    if not any(t.strip('@©')==str(cost) for t,a,b in price_words):continue
                    ui.send(x,y);time.sleep(.55)
                    hint=crop_words(capture(),(150,64,792,445))
                    def key(t):return unicodedata.normalize('NFKC',t).replace(' ','')
                    effect=''.join(t for t,a,b in hint if 325<b<378 and a>440)
                    if any(key(t)==key(wanted) for t,a,b in hint) or (m[1]=='FAKE_ANCHOR' and x==408 and '在每场战斗开始时，获得4点格挡。' in effect):
                        return (x,y),dict(type='buy',id=m[1],before=f['state']['g'][4],cost=cost)
                return
            if m[1]=='删牌' and opened:
                import gameio as ui,time
                ui.send(602,307);time.sleep(.4);fresh=capture()
                info=crop_words(fresh,(350,249,625,340))
                price=crop_words(fresh,(565,335,655,381))
                if any('从你的牌组中移除' in t for t,x,y in info) and any(t.strip('@©')==str(cost) for t,x,y in price):
                    return (602,307),dict(type='remove_service',cost=cost,before=f['state']['g'][4])
            stock=[(x,y) for t,x,y in top+bottom if t==wanted and y>80]
            if not stock and obj and obj[0]==4:
                for x,y in [(194,117),(298,117),(401,117),(504,117),(607,117),(199,270),(309,270)]:
                    if any(t==wanted for t,_,_ in crop_words(im,(x-42,y-13,x+40,y+14))):stock.append((x,y))
            if not stock and opened:
                from follow import vocab
                import gameio as ui,time
                is_relic='RELIC.'+m[1] in vocab
                is_potion='POTION.'+m[1] in vocab
                if is_relic or is_potion:
                    y=282 if is_relic else 346
                    for x in (400,460,520):
                        price_words=crop_words(im,(x-22,y+16,x+34,y+40))
                        if not any(t.strip('@©')==str(cost) for t,a,b in price_words):continue
                        ui.send(x,y);time.sleep(.5)
                        tooltip=crop_words(capture(),(260,90,795,429))
                        if any(t==wanted and 100<py<420 for t,px,py in tooltip):
                            return (x,y),dict(type='buy',id=m[1],before=f['state']['g'][4],cost=cost)
            if len(stock)!=1:return
            x,y=stock[0]
            prices=crop_words(im,(x-35,y+96,x+42,y+132))
            if any(t.strip('@©')==str(cost) and abs(px-x)<28 for t,px,py in prices):
                return (x,y),dict(type='buy',id=m[1],before=f['state']['g'][4],cost=cost)
    if kind==6:
        if (raw.startswith('THE_ARCHITECT.dialogue.') or (raw=='PROCEED' and f['state']['g'][0]==2 and f['state']['g'][1]>=48)) and sum(not l.startswith(('用 ','丢弃 ')) for l in f['labels'])==1:
            pt=unique('|'.join(map(re.escape,ARCHITECT_BUTTONS)),lambda x,y:35<x<340 and 342<y<429)
            lines=[t for t,x,y in bs if 50<x<685 and 65<y<320 and len(t)>=2]
            if pt and lines:return pt,dict(type='architect_ack' if raw=='PROCEED' else 'architect',lines=lines)
        if raw.startswith('SLIPPERY_BRIDGE.') and not bridge_card_matches(f,bs):return
        options=[compact(title(f,j)) for j,v in enumerate(f['labels']) if not v.startswith(('用 ','丢弃 '))]
        visible=[(t,x,y) for t,x,y in bs if t in options and (175<x<775 and 132<y<433 or 35<x<175 and 326<y<433)]
        selected=[(x,y) for t,x,y in visible if t==compact(title(f,i))]
        if Counter(t for t,x,y in visible)==Counter(options) and len(selected)==1:
            return selected[0],dict(type='event',options=options,id=raw)
    if kind==7:
        options=[compact(title(f,j)) for j,v in enumerate(f['labels']) if v!='离开' and not v.startswith(('用 ','丢弃 '))]
        if '离开' in f['labels']:
            onward=unique('前进',button)
            if not onward:return
            if raw=='离开':return onward,dict(type='leave_shop')
        visible=[(t,x,y) for t,x,y in bs if t in options and 120<y<310]
        if Counter(t for t,x,y in visible)!=Counter(options):return
        pt=next(((x,y-30) for t,x,y in visible if t==compact(title(f,i))),None)
        if pt and raw in ('HEAL','SMITH'):
            return pt,dict(type=raw,hp=f['state']['g'][2],max_hp=f['state']['g'][3])
    if kind==2 and raw.startswith('选 '):
        from pilot_image import crop_words
        bs=bs+crop_words(capture(),(210,403,580,447))
        if not any('选择' in t or '选取' in t for t,x,y in bs):return
        options=[compact(title(f,j).removeprefix('选 ')) for j,v in enumerate(f['labels']) if v.startswith('选 ')]
        if any(y<132 and ('选择' in t and '消耗' in t or t=='选择一张牌使其免费。') for t,x,y in bs):
            from pilot import hover_title,hand_point,move,Unreadable
            slots=[j for j,label in enumerate(f['labels']) if label.startswith('选 ')]
            if i not in slots:return
            try:
                for k,n in enumerate(options):hover_title(hand_point(k,len(options)),n)
            except Unreadable:return
            j=slots.index(i);x=hand_point(j,len(options))
            hover_title(x,options[j])
            return (x,422),dict(type='select',id=raw.split()[1])
        hits=[(t,x,y) for t,x,y in bs if t in options and 60<y<345]
        if Counter(t for t,x,y in hits)!=Counter(options) and any(t=='选择一张牌' for t,x,y in bs) and len(options)<=4:
            im=capture();w,h=im.size;hits=[]
            for j in range(len(options)):
                x=400+133*(j-(len(options)-1)/2)
                box=im.crop(((x-48)*w/800,180*h/450,(x+48)*w/800,216*h/450))
                names=[compact(t) for t,a,b in read(box,'boxes') if compact(t) in options]
                if not names:
                    from shopvision import _cards
                    text=''.join(t for t,_,_ in crop_words(im,(x-56,266,x+59,312)))
                    for label in f['labels']:
                        if not label.startswith('选 '):continue
                        ident=label.split()[1];desc=re.sub(r'\[/?\w+\]','',_cards.get(ident+'.description','')).replace('\n','')
                        pattern=re.escape(re.sub(r'\{[A-Za-z]+:diff\(\)\}','#',desc)).replace(r'\#',r'\d+')
                        if len(desc)>=15 and re.fullmatch(pattern+'(?:消耗。)?',text) and zh(ident) in options:names.append(zh(ident))
                if not names and '懒惰' in options:
                    body=''.join(t for t,px,py in crop_words(im,(x-54,270,x+55,310)))
                    if '你在每个回合不能打出超过3张牌。' in body:names=['懒惰']
                if len(names)==1:hits.append((names[0],x,196))
        wanted=compact(title(f,i).removeprefix('选 '))
        if i<15 and len(options)>5 and options.count(wanted)==1 and any('选择一张牌放入你的手牌' in t for t,x,y in bs):
            import numpy as np
            im=capture();thumb=np.asarray(im.resize((800,450)).convert('RGB'))[83:105,739:763]
            if ((thumb[:,:,0]>200)&(thumb[:,:,1]>168)&(thumb[:,:,2]<150)).sum()>10:
                matches=[]
                for j in range((i//5)*5,min((i//5+1)*5,len(options))):
                    x=168+111*(j%5);y=84+154*(j//5)
                    if any(t==options[j] for t,_,_ in crop_words(im,(x-46,y-15,x+47,y+17))):matches.append(j)
                if i in matches and len(matches)>=3:
                    return (168+111*(i%5),84+154*(i//5)),dict(type='select',id=raw.split()[1])
        transform=any('变化' in t and '选择' in t and y>401 for t,x,y in bs)
        if 0<=i<10 and (transform or any('附魔' in t and y>401 for t,x,y in bs)):
            from PIL import Image
            import numpy as np
            im=capture();thumb=np.asarray(im.resize((800,450)).convert('RGB'))[83:105,739:763]
            if len(options)<=10 or ((thumb[:,:,0]>200)&(thumb[:,:,1]>168)&(thumb[:,:,2]<150)).sum()>10:
                row=i//5;y=(137 if len(options)<=5 else 84)+154*row
                if raw=='选 HAILSTORM' and wanted=='冰雹风暴' and options.count(wanted)==1 and not transform:
                    x=168+111*(i%5)
                    body=''.join(t for t,a,b in crop_words(im,(x-60,y+65,x+58,y+114)) if abs(a-x)<30)
                    if body=='在你的回合结束时，如果你有冰霜充能球，则对所有敌人造成6点伤害。' and any(t=='迅速' for t,a,b in crop_words(im,(575,379,790,448))):
                        return (x,y),dict(type='select',id='HAILSTORM',title=wanted,enchant=True,enchantment='迅速')
                for k,expected in enumerate(options[row*5:row*5+5]):
                    x=168+111*k
                    if not any(t==expected for t,_,_ in crop_words(im,(x-45,y-15,x+44,y+16))):break
                else:
                    labels=[t for t,a,b in crop_words(im,(580,380,796,448)) if 1<len(t)<8 and 600<a<723 and 385<b<418]
                    return (168+111*(i%5),y),dict(type='select',id=raw.split()[1],title=wanted,enchant=not transform,transform=transform,enchantment=labels[0] if len(labels)==1 else None)
        if i<15 and any('移除' in t and y>401 for t,x,y in bs):
            import numpy as np
            from pilot_image import crop_words
            im=capture();rgb=np.asarray(im.resize((800,450)).convert('RGB'))
            thumb=rgb[83:105,739:763]
            top=((thumb[:,:,0]>200)&(thumb[:,:,1]>168)&(thumb[:,:,2]<150)).sum()>10
            if top:
                y=84+154*(i//5);x=168+111*(i%5)
                words=crop_words(im,(x-44,y-14,x+44,y+14))
                saved=__import__('verified_map').active_save()
                if saved and len(saved['players'][0]['deck'])>i:
                    deck=saved['players'][0]['deck']
                    unique=[card for card in deck if card['id']=='CARD.'+raw.split()[1] and card.get('current_upgrade_level',0)==wanted.count('+')]
                    if len(unique)==1 and options.count(wanted)==1 and any(t==wanted for t,_,_ in words):
                        return (x,y),dict(type='select',id=raw.split()[1],title=wanted,remove=True)
                    if '选 ASCENDERS_BANE' not in f['labels']:deck=[card for card in deck if card['id']!='CARD.ASCENDERS_BANE']
                    if i>=len(deck):return
                    card=deck[i]
                    recorded=compact(zh(card['id'].split('.')[-1]))+'+'*card.get('current_upgrade_level',0)
                    if recorded==wanted and any(t==wanted for t,_,_ in words):
                        return (x,y),dict(type='select',id=raw.split()[1],title=wanted,remove=True)
        if any('升级' in t and y>400 for t,x,y in bs) and options.count(wanted)==1:
            from verified_map import active_save
            saved=active_save()
            matches=[card for card in saved['players'][0]['deck'] if card['id']=='CARD.'+raw.split()[1] and card.get('current_upgrade_level',0)==wanted.count('+')] if saved else []
            if len(matches)==1:
                im=capture();w,h=im.size
                if i>=15 and len(options)>15:
                    import gameio as ui,time
                    if ui.u.GetForegroundWindow()!=ui.window().value:return
                    ui.send(452,332)
                    for _ in range(10):ui.u.mouse_event(0x800,0,0,-120,0);time.sleep(.035)
                    time.sleep(.42);im=capture()
                    x=168+111*(i%5)
                    hits=[(a,b) for t,a,b in crop_words(im,(x-46,60,x+47,412)) if t==wanted]
                    if len(hits)==1:return hits[0],dict(type='select',id=raw.split()[1],title=wanted,upgrade=True)
                    if raw=='选 THUNDER' and wanted=='雷霆':
                        words=crop_words(im,(x-56,39,x+57,390))
                        for j,(line,a,b) in enumerate(words):
                            if line=='每当你激发闪电充能球' and ''.join(w[0] for w in words[j:j+3])=='每当你激发闪电充能球时，对被命中的敌人造成8点伤害。':
                                return (a,b),dict(type='select',id='THUNDER',title=wanted,upgrade=True)
                    # The last page can clip an earlier row beneath the relic bar.
                    # Scan the same verified grid column towards the top in small increments.
                    for _ in range(12):
                        if ui.u.GetForegroundWindow()!=ui.window().value:return
                        ui.u.mouse_event(0x800,0,0,120,0);time.sleep(.28)
                        words=crop_words(capture(),(x-48,67,x+48,401))
                        hits=[(a,b) for t,a,b in words if t==wanted]
                        if len(hits)==1:return hits[0],dict(type='select',id=raw.split()[1],title=wanted,upgrade=True)
                found=[]
                for y in (84,238,392):
                    for x in (168,280,391,502,612):
                        words=crop_words(im,(x-49,y-16,x+45,y+15))
                        if any(t==wanted for t,_,_ in words):found.append((x,y))
                        elif wanted=='挑衅' and (x,y)==((168,280,391,502,612)[i%5],84+154*(i//5)) and any(t=='挑畔' for t,_,_ in words):
                            neighbours=[j for j in range((i//5)*5,min(len(options),(i//5+1)*5)) if j!=i]
                            if all(any(t==options[j] for t,_,_ in crop_words(im,(122+111*(j%5),y-15,215+111*(j%5),y+17))) for j in neighbours):found.append((x,y))
                if len(found)==1:return found[0],dict(type='select',id=raw.split()[1],title=wanted,upgrade=True)
        if Counter(t for t,x,y in hits)==Counter(options) and options.count(wanted)==1:
            point=next((x,y) for t,x,y in hits if t==wanted)
            return point,dict(type='select',id=raw.split()[1])
        if any('抽牌堆顶' in t and '选择' in t for t,x,y in bs if y>400):
            grid=sorted(hits,key=lambda p:(round(p[2]/14),p[1]))
            slots=[j for j,label in enumerate(f['labels']) if label.startswith('选 ')]
            if [t for t,x,y in grid]==options and i in slots:
                t,x,y=grid[slots.index(i)]
                return (x,y),dict(type='select',id=raw.split()[1])
    if kind==3 and not panel:
        available=[]
        titles=[compact(title(f,j).removeprefix('拿 ')) for j,v in enumerate(f['labels']) if v.startswith('拿 ')]
        for t,x,y in bs:
            if t in titles and 60<y<255:available.append((t,x,y))
        if Counter(t for t,_,_ in available)!=Counter(titles) and any(t=='选择一张牌' for t,x,y in bs):
            im=capture();w,h=im.size;available=[]
            for j in range(len(titles)):
                x=400+139*(j-(len(titles)-1)/2)
                box=im.crop(((x-50)*w/800,184*h/450,(x+50)*w/800,220*h/450))
                texts=[compact(t) for t,a,b in read(box,'boxes')]
                if not any(t in titles for t in texts):
                    from pilot_image import crop_words
                    texts.extend(t for t,a,b in crop_words(im,(x-48,183,x+48,219)))
                hits=[t for t in texts if t in titles]
                if not hits:
                    from shopvision import _cards
                    from pilot_image import crop_words
                    printed=''.join(t for t,px,py in crop_words(im,(x-54,273,x+57,316)))
                    descriptions=[]
                    for label in f['labels']:
                        if not label.startswith('拿 '):continue
                        desc=re.sub(r'\[/?\w+\]','',_cards.get(label.split()[1]+'.description','')).replace('\n','')
                        pattern=re.escape(re.sub(r'\{[A-Za-z]+:diff\(\)\}','#',desc)).replace(r'\#',r'\d+')
                        if len(desc)>=15 and re.fullmatch(pattern,printed):descriptions.append(zh(label.split()[1]))
                    if len(descriptions)==1 and descriptions[0] in titles:hits=descriptions
                    similar=[(n,label.split()[1]) for n,label in zip(titles,[l for l in f['labels'] if l.startswith('拿 ')])
                             if any(len(t)==len(n) and len(n)>=2 and sum(a!=b for a,b in zip(t,n))==1 for t in texts)]
                    if len(similar)==1:
                        n,card=similar[0]
                        desc=re.sub(r'\[/?\w+\]','',_cards.get(card+'.description',''))
                        clean=re.sub(r'\{[A-Za-z]+:diff\(\)\}','#',desc).replace('\n','')
                        exact=re.escape(clean).replace(r'\#',r'\d+')
                        if (clean and re.fullmatch(exact,printed)) or (len(n)>=3 and any(len(part)>=8 and part in printed for part in re.findall(r'[\u4e00-\u9fff]+',desc))):hits=[n]
                if not hits and '鞭打' in titles and any(t in ('鞭便打','革便打','苹便打') for t in texts):
                    body={t for t,a,b in bs if abs(a-x)<52 and 275<b<313}
                    if {'给予13层灾厄。','抽1张牌。'}<=body:hits=['鞭打']
                if len(hits)==1:available.append((hits[0],x,202))
        if Counter(t for t,_,_ in available)!=Counter(titles):return
        if raw=='Skip':
            pt=unique('跳过',lambda x,y:300<x<500 and 345<y<416)
            if pt:return pt,dict(type='skip')
        else:
            wanted=compact(title(f,i).removeprefix('拿 '))
            hits=[(x,y) for t,x,y in available if t==wanted]
            if len(hits)==1:return hits[0],dict(type='take',id=raw.split()[1])
    if kind==5 and panel:
        if any(re.search(r'\d+金币',t) for t,x,y in bs):return
        has_cards=any('添加' in t and '牌' in t for t,x,y in bs)
        if ('领 卡牌奖励' in f['labels'])!=has_cards and not (declined and has_cards and '领 卡牌奖励' not in f['labels']):return
        if raw=='领 SpecialCardReward':
            pt=unique('取回你被偷走的牌[。！]?',lambda x,y:300<x<495 and 145<y<315)
            if pt:return pt,dict(type='recover_stolen')
        if raw=='领 卡牌奖励':
            hits=sorted([(x,y) for t,x,y in bs if '牌' in t and '添加' in t and 305<x<495 and 150<y<342],key=lambda z:z[1])
            slots=[j for j,label in enumerate(f['labels']) if label==raw]
            if len(hits)==len(slots)+len(skipped_rows):
                hits=[pt for j,pt in enumerate(hits) if j not in skipped_rows]
            if len(hits)==len(slots) and i in slots:return hits[slots.index(i)],dict(type='open_reward',rank=slots.index(i))
        elif raw.startswith(('领 药水','领 遗物')):
            wanted=compact(zh(raw.split()[-1]))
            pt=unique(re.escape(wanted),lambda x,y:300<x<490 and 145<y<310)
            if not pt:
                from follow import names
                matches=[(x,y) for t,x,y in bs if 300<x<490 and 145<y<310 and len(t)>=3 and wanted.startswith(t)
                         and {n for n in names.values() if n.startswith(t)}=={wanted}]
                if len(matches)==1:pt=matches[0]
            if not pt and raw.split()[-1]=='EXPLOSIVE_AMPOULE':
                import gameio as ui,time
                from pilot_image import crop_words
                pt=unique('爆炸安[部瓿]?',lambda x,y:300<x<490 and 145<y<310)
                if pt:
                    ui.send(*pt);time.sleep(.45)
                    info=''.join(t for t,x,y in crop_words(capture(),(32,98,321,306)))
                    if not re.search(r'对所有敌人造成\d+点伤害',info):return
            if not pt and raw.startswith('领 药水'):
                from pilot_image import crop_words
                import gameio as ui,time
                for t,x,y in bs:
                    if not (305<x<490 and 145<y<315 and len(t)>=2 and t in wanted):continue
                    ui.send(x,y);time.sleep(.45)
                    if potion_description(raw.split()[-1],crop_words(capture(),(32,98,321,329))):pt=(x,y);break
            if pt:return pt,dict(type='item',id=raw.split()[-1])
        elif raw=='离开':
            pt=unique('跳过|前进|离开',button)
            if pt:return pt,dict(type='leave')
    if kind==5 and raw=='离开' and not panel:
        pt=unique('前进',button)
        if pt:return pt,dict(type='leave')
    return None

def skipped_reward_rows(proof):
    import json
    skipped=[];last=None
    if not proof.exists():return skipped
    tail=[]
    for line in reversed(proof.read_text(encoding='utf8').splitlines()):
        r=json.loads(line)
        if r.get('screen_action',{}).get('type') not in ('open_reward','skip','take'):break
        tail.append(r)
    for r in reversed(tail):
        kind=r['screen_action']['type']
        if kind=='open_reward':
            rows=sorted(y for t,x,y in r['observed'] if '添加' in t and '牌' in t and 305<x<495 and 150<y<342)
            remaining=[j for j in range(len(rows)) if j not in skipped]
            rank=r['screen_action'].get('rank',r['index'])
            last=remaining[rank] if rank<len(remaining) else None
        elif last is not None:
            if kind=='skip':skipped.append(last)
            else:skipped=[j-(j>last) for j in skipped]
            last=None
    return skipped

def bridge_card_matches(f,bs):
    from follow import name
    for j,label in enumerate(f['labels']):
        if label.endswith('.OVERCOME'):
            card=f['state']['c'][j][2]
            if not card:return False
            return any(t.startswith(name(card[1])) and '牌组' in t and '移除' in t for t,x,y in bs)
    return False

def received(expect,tail,bs):
    typ=expect['type']
    if typ in ('architect','architect_ack'):
        return (not any(t in expect['lines'] for t,x,y in bs)
                and any(t in ('继续','前进','胜利','返回') or len(t)>5 and 60<y<320 for t,x,y in bs))
    if typ=='recover_stolen':
        if re.search(r'obtained CARD\.\w+ from special card reward',tail):return True
        return (any('搜刮' in t for t,x,y in bs) and any('添加' in t and '牌' in t for t,x,y in bs)
                and not any('偷走' in t for t,x,y in bs))
    if typ=='open_shop':
        if expect.get('fake'):return sum(t.strip('@©').isdecimal() and 110<y<387 for t,x,y in bs)>=3
        return any(t in ('攻击','技能','能力') and y>80 for t,x,y in bs)
    if typ=='close_shop':return any(t=='前进' and 620<x<760 for t,x,y in bs)
    if typ=='leave_shop':return any(t=='图例' for t,x,y in bs) or 'MapVote' in tail
    if typ=='buy':
        from pilot_image import crop_words
        return any(t==str(expect['before']-expect['cost']) and 164<x<210 and 15<y<34 for t,x,y in bs+crop_words(capture(),(143,8,201,41)))
    if typ=='remove_service':return any('移除' in t and ('选择' in t or '一张' in t or '1张' in t) for t,x,y in bs)
    if typ=='event':
        if expect['id'].startswith('COLORFUL_PHILOSOPHERS.'):
            return (any('搜刮' in t for t,x,y in bs)
                    and sum('添加' in t and '牌' in t and 305<x<495 for t,x,y in bs)==3)
        return (not any(t in expect['options'] for t,x,y in bs if (175<x<775 and 132<y<433 or 35<x<175 and 326<y<433))
                and any(t in ('前进','继续','离开','图例') or '选择' in t for t,x,y in bs))
    if typ in ('discard','use'):
        verb='discarding' if typ=='discard' else 'using'
        if 'target' in expect:
            return re.findall(r'Player 1 using potion (\w+) \(targeting (.*?) \(index (\d+)\)\)',tail)==[(expect['id'],expect['enemy'],expect['target'])]
        return re.findall(r'Player 1 '+verb+r' potion (\w+)',tail)==[expect['id']]
    if typ=='open_map':return any(t=='图例' for t,x,y in bs) or 'MapVote' in tail
    if typ=='ack_event':return any(t in ('图例','前进') for t,x,y in bs) or 'MapVote' in tail
    if typ=='open_chest':return any('搜刮' in t or t in ('前进','图例','里面有什么？','里面有什么?') for t,x,y in bs)
    if typ=='auto_relic':
        return (expect['id'] in tail or any(t in ('前进','图例') for t,x,y in bs)) and not any('里面有什么' in t for t,x,y in bs)
    if typ in ('treasure','skip_treasure'):
        return any(t in ('前进','图例') for t,x,y in bs) and not any('里面有什么' in t for t,x,y in bs)
    if typ=='map':
        votes=re.findall(r'MapVote .*?coord: \((\d+), (\d+)\)',tail)
        return votes==[(str(expect['col']),str(expect['row']))]
    if typ=='auto_gold':return f"obtained {expect['amount']} gold from reward" in tail
    if typ=='take':return re.search(r'obtained CARD\.'+re.escape(expect['id'])+r' from card reward',tail) is not None
    if typ=='item':return re.search(r'obtained (?:POTION|RELIC)\.'+re.escape(expect['id'])+r' from',tail) is not None
    if typ=='select':return re.findall(r'chose cards \[([^\]]*)\]',tail)==[expect['id']]
    if typ=='HEAL':
        return any(t=='前进' for t,x,y in bs) and any(m and int(m[1])>=expect['hp'] and int(m[2])==expect['max_hp'] for t,x,y in bs if y<45 for m in [re.fullmatch(r'(\d+)/(\d+)',t)])
    if typ=='SMITH':return any('升级' in t or '锻造' in t for t,x,y in bs if y>335 or y<145) and not any(t=='休息' for t,x,y in bs)
    if typ=='open_reward':return 'selected card reward' in tail
    if typ=='leave':return any(t in ('图例','前进') or (t=='继续' and 380<x<620 and 185<y<390) for t,x,y in bs) and not any('搜刮' in t for t,x,y in bs)
    if typ=='skip':return not re.search(r'obtained CARD\.',tail) and any('搜刮' in t or t=='前进' for t,x,y in bs)
    return False

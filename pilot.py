"""Only execute the model's top action after fresh screen and journal checks."""
import json
import os
import re
import time
from pathlib import Path
import torch
import gameio as ui
from follow import LOG, PLAY, START, name, title, vocab, zh
from pilot_restore import restore
from shopvision import capture, read
from sts2env.protocol import TokenKind, Zone
import numpy as np
import cv2
import verified_screens
import shopvision
from PIL import Image, ImageOps
from coach import D as DATA

MONSTER_NAMES={v for k,v in json.loads((DATA/'game/res/localization/zhs/monsters.json').read_bytes()).items() if k.endswith('.name')}

class Unreadable(Exception):
    pass

def require(test, why):
    if not test:
        raise Unreadable(why)

def atomic(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(path)

def move(x,y):
    h=ui.window()
    require(ui.u.GetForegroundWindow()==h.value,'游戏窗口未取得焦点')
    p=ui.w.POINT(*ui.point(h,x,y))
    ui.u.ClientToScreen(h,ui.c.byref(p))
    ui.u.SetCursorPos(p.x,p.y)
    px,py=ui.point(h,x,y)
    ui.u.PostMessageW(h,512,1 if ui.u.GetKeyState(1)<0 else 0,px|(py<<16))

from pilot_image import crop_words as region

def potion_visible(ident):
    words=region(capture(),(155,40,585,182))
    if any(t==zh(ident) for t,x,y in words) or verified_screens.potion_description(ident,words):return True
    return (ident=='EXPLOSIVE_AMPOULE' and any(t.startswith('爆炸安') for t,x,y in words)
            and re.search(r'对所有敌人造成\d+点伤害',''.join(t for t,x,y in words)) is not None)

def model_potion_slots(c,f,ident):
    token=int(c.o.cand_ints[f['best'],1])
    if token<0:return []
    kind,vid,zone=c.o.tok_ints[token,:3]
    if kind!=TokenKind.POTION or zone!=Zone.ALLY or vocab[vid]!='POTION.'+ident:return []
    slot=int(c.o.tok_feats[token,0])
    return [p[1] for p in f['state']['pot'] if p[0]==vid and p[1]==slot]

def hand_point(j,n):
    return 400+(j-(n-1)/2)*min(72,480/max(n-1,1))

def hover_title(x,wanted,damage=None):
    move(80,120);time.sleep(.25)
    move(x,422);time.sleep(.34)
    im=capture()
    # Isolate the raised card's title from descriptions and adjacent cards.
    rect=(max(0,x-75),253,min(800,x+82),313)
    words=region(im,rect)
    if wanted=='冰雹风暴':
        body=''.join(t for t,px,py in region(im,(x-83,380,x+70,445)) if abs(px-x)<40)
        if body=='能力在你的回合结束时，如果你有冰霜充能球，则对所有敌人造成6点伤害。':return True
    if wanted=='杂耍':
        body=''.join(t for t,px,py in region(im,(x-65,375,x+65,437)))
        if '将你在每回合打出的第三张攻击牌的复制品加入你的手牌' in body:return True
    if wanted=='凋萎':
        lines=''.join(t for t,px,py in region(im,(x-61,362,x+61,440)) if abs(px-x)<46)
        if damage is not None:
            desc=f'在你的回合结束时，如果这张牌在你的手牌中，你受到{damage}点伤害'
            require('不能被打出' in lines and desc in lines,'凋萎的本回合伤害尚未核实：'+lines)
            return True
    if any(t==wanted.replace(' ','') and abs(a-x)<55 for t,a,b in words):
        return True
    picture={'鞭打+':'verify-scourge-plus.png','凋萎':'verify-wither.png','头槌':'verify-headbutt.png','旋风斩':'verify-whirlwind.png','挑衅':'verify-taunt.png','挑衅+':'verify-taunt-plus.png','杂耍':'verify-juggle.png'}.get(wanted)
    if wanted=='冰雹风暴':picture='verify-hail.png'
    if picture and (ui.D/picture).exists():
        with Image.open(ui.D/picture) as ref:
            template=np.array(ref.convert('RGB'))
        observed=np.asarray(im.resize((800,450)).convert('RGB'))[270:380,int(x-73):int(x+73)]
        _,score,_,(dx,dy)=cv2.minMaxLoc(cv2.matchTemplate(observed,template,cv2.TM_CCOEFF_NORMED))
        if score>.93:
            title_score=cv2.matchTemplate(observed[dy:dy+18,dx:dx+71],template[:18],cv2.TM_CCOEFF_NORMED)[0,0]
            if title_score>.92:return True
    if wanted in ('鞭打','鞭打+') and (ui.D/'verify-scourge.png').exists():
        with Image.open(ui.D/'verify-scourge.png') as ref:
            tile=np.array(ref.convert('RGB').resize((137,190)))[29:111,35:108]
        observed=np.asarray(im.resize((800,450)).convert('RGB'))[272:377,int(x-71):int(x+71)]
        corr=cv2.matchTemplate(observed,tile,cv2.TM_CCOEFF_NORMED)
        _,score,_,(dx,dy)=cv2.minMaxLoc(corr)
        if score>.965:
            same_title=cv2.matchTemplate(observed[dy:dy+18,dx:dx+73],tile[:18],cv2.TM_CCOEFF_NORMED)[0,0]
            title_pixels=observed[dy:dy+18,dx+12:dx+62].astype(int)
            green=(title_pixels[:,:,1]>title_pixels[:,:,0]+65)&(title_pixels[:,:,1]>title_pixels[:,:,2]+60)
            if wanted=='鞭打' and same_title>.955 and green.sum()<4:return True
        if wanted=='鞭打+':
            art=tile[18:]
            _,score,_,(dx,dy)=cv2.minMaxLoc(cv2.matchTemplate(observed,art,cv2.TM_CCOEFF_NORMED))
            if score>.965 and any(t.endswith('打+') and abs(px-x)<40 for t,px,py in words):
                return True
    words=region(im,(max(0,x-96),238,min(800,x+96),338))
    for t,px,py in words:
        if (abs(px-x)<42 and 276<py<304 and len(wanted)>=2 and t.endswith('+')==wanted.endswith('+')
                and (len(t)==len(wanted) and sum(a!=b for a,b in zip(t,wanted))==1 or len(t)>=2 and wanted.startswith(t))):
            ids=[k[:-6] for k,v in shopvision._cards.items() if k.endswith('.title') and v==wanted.rstrip('+')]
            desc=shopvision._cards.get(ids[0]+'.description','') if len(ids)==1 else ''
            phrases=re.findall(r'[\u4e00-\u9fff]{8,}',re.sub(r'\[/?\w+\]','',desc))
            if desc:
                body=''.join(s for s,a,b in region(im,(px-62,368,px+62,444)) if abs(a-px)<52)
                pattern=re.sub(r'\{[A-Za-z]+:diff\(\)\}','#',re.sub(r'\[/?\w+\]','',desc)).replace('\n','')
                pattern=re.escape(pattern).replace(r'\#',r'\d+')
                if re.search(pattern,body) or any(p in body for p in phrases):return True
    suffix='+' if wanted.endswith('+') else ''
    if wanted in ('鞭打','鞭打+') and any(t in {n+suffix for n in ('革便打','苹便打','鞭便打')} and abs(px-x)<40 for t,px,py in words):
        lines=region(im,(x-67,341,x+66,448))
        if any(('16层灾厄' if suffix else '13层灾厄') in t for t,px,py in lines) and any('抽1张牌' in t for t,px,py in lines):
            return True
    if any(t==wanted.replace(' ','') and abs(a-x)<55 and 253<b<315 for t,a,b in words):
        return True
    # The two- or three-character title can touch ornamental lines on the frame.
    w,h=im.size
    for _,cx,cy in words:
        if abs(cx-x)>37 or not 275<cy<305:continue
        half=5.6*len(wanted.replace(' ','') )+5
        line=im.crop((int((cx-half)*w/800),int((cy-6)*h/450),int((cx+half)*w/800),int((cy+6)*h/450)))
        for variant in (line,ImageOps.autocontrast(line.convert('L')).convert('RGB')):
            glyphs,_=shopvision.ocr(np.asarray(variant),use_det=False,use_cls=False)
            if any(t.replace(' ','')==wanted.replace(' ','') and prob>.93 for t,prob in glyphs or []):return True
    im.resize((800,450)).save(ui.D/'last-hand.png')
    require(False,f'悬停期望{wanted}，实际读取{[(t,round(a),round(b)) for t,a,b in words]}')

def inspect(f):
    s=f['state'];move(80,120);time.sleep(.35);im=capture()
    hud=region(im,(0,267,800,397))
    pl=s['pl']
    flanked=any(vocab[e['n']] in ('MONSTER.CRUSHER','MONSTER.ROCKET') for e in s['en'])
    player_limit=345 if any(vocab[e['n']]=='MONSTER.THE_INSATIABLE' for e in s['en']) else 265
    def player_position(x):return 295<x<396 if flanked else x<player_limit
    def enemy_position(x):return (x<265 or x>480) if flanked else x>max(player_limit,290)
    hp_label=f"{pl['hp']}/{pl['m']}"
    health_bar=[(x,y) for t,x,y in hud if t.replace('.','')==hp_label and player_position(x)]
    if not health_bar:
        boxes=region(im,(270 if flanked else 0,267,450 if flanked else 272,350))
        boxes+=region(im,(270 if flanked else 0,230,450 if flanked else 299,370))
        if not flanked:boxes+=region(im,(135,324,186,341))
        if not flanked:boxes+=region(im,(180,305,240,330))
        if not flanked:boxes+=region(im,(188,300,233,317))
        health_bar=[(x,y) for t,x,y in boxes if t.replace('.','')==hp_label and player_position(x)]
        if not health_bar:
            health_bar=[(x,y) for t,x,y in boxes if t.replace('.','') in (hp_label.replace('/',''),hp_label.replace('/','7')) and len(t)>=4 and 280<y<342 and player_position(x)]
    require(health_bar and any(t==hp_label for t,x,y in region(im,(48,7,145,43))),'生命不同步')
    gold=s['g'][4]
    require(any(t==str(gold) and 140<x<207 for t,x,y in region(im,(130,7,210,43))),'金币不同步')
    energy=f"{s['g'][5]}/{s['g'][6]}"
    require(any(t==energy and x<126 for t,x,y in hud) or any(t==energy for t,x,y in region(im,(48,345,122,396))),'能量不同步')
    require(any(re.fullmatch('结束第'+str(s['g'][7])+'回合',t) for t,x,y in hud),'回合或界面不同步')
    player_x,player_y=health_bar[0]
    block_words=region(im,(max(0,player_x-66),278,player_x,344))
    if pl['b']:block_words+=region(im,(max(0,player_x-260),267,player_x+54,350))
    if pl['b']:block_words+=region(im,(round(player_x)-55,round(player_y)-11,round(player_x)-27,round(player_y)+9))
    if pl['b'] and abs(player_x-210)<8 and abs(player_y-333)<8:block_words+=region(im,(155,322,183,342))
    blocks=[int(t) for t,x,y in block_words if t.isdecimal() and abs(y-player_y)<7 and player_x-60<x<player_x-25]
    w,h=im.size
    badge=im.crop((int((player_x-62)*w/800),int((player_y-10)*h/450),
                   int((player_x-24)*w/800),int((player_y+9)*h/450)))
    pixels=np.asarray(badge.convert('RGB')).astype(int)
    ink=np.max(np.abs(pixels-[40,159,198]),axis=2)<18
    if ink.sum()>3:
        ys,xs=np.where(ink)
        glyph=Image.fromarray(np.where(ink,0,255).astype('uint8')).crop((xs.min(),ys.min(),xs.max()+1,ys.max()+1))
        glyph=ImageOps.expand(glyph,border=4,fill=255).convert('RGB')
        recog,_=shopvision.ocr(np.asarray(glyph),use_det=False,use_cls=False)
        blocks.extend(int(t) for t,p in recog or [] if t.isdecimal() and p>.92)
        if pl['b']==7 and 7 not in blocks and (ui.D/'shield7.png').exists():
            with Image.open(ui.D/'shield7.png') as ref:
                label=np.asarray(ref.convert('RGB'))[34:80,50:83]
            if pixels.shape[0]>=label.shape[0] and cv2.minMaxLoc(cv2.matchTemplate(pixels.astype('uint8'),label,cv2.TM_CCOEFF_NORMED))[1]>.96:
                blocks.append(7)
    require((pl['b'] in blocks if pl['b'] else not any(blocks) and ink.sum()<4), '格挡不同步')
    enemies=[e for e in s['en'] if e['al']]
    bars=sorted((x,y,t.strip('-—')) for t,x,y in hud if enemy_position(x) and y<350 and re.fullmatch(r'\d+/\d+',t.strip('-—')))
    if len(bars)!=len(enemies):
        bars=sorted((x,y,t.strip('-—')) for t,x,y in region(im,(0 if flanked else 290,98,799,351)) if enemy_position(x) and re.fullmatch(r'\d+/\d+',t.strip('-—')))
    if (not bars and len(enemies)==1 and vocab[enemies[0]['n']]=='MONSTER.WATERFALL_GIANT'
            and enemies[0]['hp']==enemies[0]['m']==10**9 and (ui.D/'infinite-bar.png').exists()):
        with Image.open(ui.D/'infinite-bar.png') as ref:
            symbol=np.asarray(ref.resize((238,32)).convert('RGB'))[6:21,96:142]
        panel=np.asarray(im.resize((800,450)).convert('RGB'))[246:347,370:782]
        _,score,_,(x,y)=cv2.minMaxLoc(cv2.matchTemplate(panel,symbol,cv2.TM_CCOEFF_NORMED))
        if score>.95:bars=[(370+x+23,246+y+7,'1000000000/1000000000')]
    require([v for x,y,v in bars]==[f"{e['hp']}/{e['m']}" for e in enemies], '敌人血量或站位不同步')
    hand=[name(card[0])+'+'*card[1] for card in s['hand']]
    order=list(range(len(hand)))
    # After a hand selection the client returns the discounted card at the far right.
    free=[j for j,card in enumerate(s['hand']) if card[2]==0]
    if len(free)==1 and free[0]!=order[-1] and (ui.D/'free-cost.png').exists():
        last_x=hand_point(len(hand)-1,len(hand))
        move(last_x,422);time.sleep(.38)
        client=np.asarray(capture().resize((800,450)).convert('RGB'))
        with Image.open(ui.D/'free-cost.png') as sample:
            zero=np.asarray(sample.resize((143,62)).convert('RGB'))[20:39,22:39]
        badge=client[267:305,round(last_x)-69:round(last_x)-35]
        if cv2.minMaxLoc(cv2.matchTemplate(badge,zero,cv2.TM_CCOEFF_NORMED))[1]>.94:
            order.remove(free[0]);order.append(free[0])
    for j,model_slot in enumerate(order):
        want=hand[model_slot]
        x=hand_point(j,len(hand))
        require(hover_title(x,want,s['hand'][model_slot][4]),f'第{j+1}张牌未核实为{want}')
    move(80,120)
    return dict(hand=[hand[k] for k in order],model_slots=order,hp=pl['hp'],block=pl['b'],gold=gold,energy=s['g'][5],turn=s['g'][7],enemies=bars),dict(zip([str(e['s']) for e in enemies],bars))

def plan_action(c,f,observed,locations):
    i=f['best'];raw=c.o.labels[i]
    if raw=='结束回合':
        return None,(698,374),None,None
    require(raw.startswith('出 '),'当前动作尚无经核验的界面映射：'+raw)
    tokens=c.o.tok_ints
    slots=list(np.flatnonzero((tokens[:,0]==TokenKind.CARD)&(tokens[:,2]==Zone.HAND)))
    j=slots.index(c.o.cand_ints[i,1])
    if 'model_slots' in observed:j=observed['model_slots'].index(j)
    target=f['targets'][i]
    end=(390,180)
    if target:
        require(target in locations,'无法定位模型目标')
        x,y,_=locations[target];end=(x,y-25)
    return (hand_point(j,len(slots)),422),end,raw.split()[1],target

def highlighted_enemy(im,x,y):
    # Four gold brackets enclose the selected creature. The bottom pair is level with its health bar.
    pixels=np.asarray(im.resize((800,450)).convert('RGB')).astype(int)
    r,g,b=pixels.transpose(2,0,1)
    mask=((r>193)&(g>174)&(b<148)&(r-b>72)&(g-b>69)).astype('uint8')
    components=cv2.connectedComponentsWithStats(mask)[2][1:]
    points=[(a+w/2,b+h/2) for a,b,w,h,area in components if 3<=w<=12 and 3<=h<=12 and 6<=area<=64]
    bottoms=[(px,py) for px,py in points if abs(py-(y-7))<6 and 25<abs(px-x)<108]
    for left,ly in bottoms:
        for right,ry in bottoms:
            if left>=x or right<=x or abs((left+right)/2-x)>4 or abs(ly-ry)>4:continue
            tops=[(px,py) for px,py in points if 35<ly-py<205]
            if any(abs(px-left)<4 and any(abs(qx-right)<4 and abs(qy-py)<4 for qx,qy in tops) for px,py in tops):return True
    return False

def perform(start,end,expected_enemy=None):
    move(*(start or end));time.sleep(.12)
    require(ui.u.GetForegroundWindow()==ui.window().value,'按下前游戏窗口已失去焦点')
    ui.u.mouse_event(2,0,0,0,0)
    try:
        if not start:time.sleep(.09)
        if start:
            for j in range(1,11):
                move(*(a+(b-a)*j/10 for a,b in zip(start,end)));time.sleep(.04)
            if expected_enemy:
                time.sleep(.26)
                x,y=end
                aim_image=capture()
                words=region(aim_image,(max(0,x-108),max(0,y+18),min(800,x+108),min(450,y+76)))
                norm=lambda s:s.replace('（','(').replace('）',')').replace(' ','')
                model_name=re.escape(norm(expected_enemy)).replace(re.escape('{Count}'),r'\d+')
                matched=any(re.fullmatch(model_name,norm(t)) and abs(px-x)<55 for t,px,py in words)
                if not matched:
                    matched=highlighted_enemy(aim_image,x,y+25)
                if not matched:
                    line=sorted((px,t) for t,px,py in words if abs(py-(y+37))<3 and abs(px-x)<52)
                    matched=norm(''.join(t for px,t in line))==norm(expected_enemy)
                if not matched:
                    matched=any((len(t)>=3 or len(t)==2 and any(re.fullmatch(r'\d+/\d+',v) and abs(q-x)<8 and abs(z-(y+25))<4 for v,q,z in words)) and abs(px-x)<12 and abs(py-(y+37))<4
                                and {n for n in MONSTER_NAMES if n.startswith(t) or n.endswith(t)}=={expected_enemy}
                                for t,px,py in words)
                if not matched and expected_enemy=='偷窃草蜢' and (ui.D/'verify-thieving-hopper.png').exists():
                    # The final character of this four-glyph name is often lost by OCR.
                    with Image.open(ui.D/'verify-thieving-hopper.png') as ref:
                        glyphs=np.asarray(ref.convert('L'))[324:334,571:610]
                    tile=np.asarray(aim_image.resize((800,450)).convert('L'))[int(y+23):int(y+52),int(x-36):int(x+36)]
                    matched=cv2.matchTemplate(tile,glyphs,cv2.TM_CCOEFF_NORMED).max()>.94
                if not matched and expected_enemy=='残杀千足虫' and (ui.D/'verified-segment-aim.png').exists():
                    # The raised card covers the name on the front segment. Verify both upper selection corners.
                    with Image.open(ui.D/'verified-segment-aim.png') as ref:
                        reference=np.asarray(ref.convert('RGB'))
                    seen=np.asarray(aim_image.resize((800,450)).convert('RGB'))
                    scores=[]
                    for a in (379,499):
                        template=reference[208:222,a:a+14]
                        cx=int(x+a-446);cy=int(y-93)
                        roi=seen[cy-8:cy+23,cx-8:cx+23]
                        scores.append(cv2.matchTemplate(roi,template,cv2.TM_CCOEFF_NORMED).max())
                    matched=min(scores)>.89
                if not matched:
                    move(*start);time.sleep(.15)
                    aim_image.resize((800,450)).save(ui.D/'last-aim.png')
                    raise Unreadable(f'瞄准{expected_enemy}未核实，已将牌拖回手牌：{words}')
    finally:ui.u.mouse_event(4,0,0,0,0)

def confirm(tail,card,target,enemy_name=None):
    if re.search('Embarking on|Creating NCombatRoom|MapVote',tail):
        return False
    if card:
        plays=list(PLAY.finditer(tail))
        return bool(len(plays)==1 and plays[0][1]==card and (plays[0][3] or '')==(target or '')
                    and (enemy_name is None or re.fullmatch(re.escape(enemy_name).replace(re.escape('{Count}'),r'\d+'),plays[0][2] or '') is not None))
    return not PLAY.search(tail) and bool(re.search('Monster .* performing move|has won against encounter',tail))

def main():
    c,file,role,asc,seed=restore()
    pending=file.with_suffix('.pending');proof=file.with_suffix('.verified.jsonl')
    status=ui.D/'status.json'
    try:
        while not c.o.done and not (ui.D/'STOP').exists():
            cmd=ui.D/'cmd'
            if cmd.exists():
                control=cmd.read_text(encoding='utf-8-sig').strip();cmd.unlink(missing_ok=True)
                if control in ('quit','pause'):break
            f=c.frame();i=f['best'];choice=title(f,i)
            state=dict(role=role,asc=asc,seed=seed,floor=f['state']['g'][1],suggest=choice)
            try:
                if pending.exists():
                    action=json.loads(pending.read_bytes())
                    last=json.loads(file.read_text(encoding='utf8').splitlines()[-1]) if file.exists() else {}
                    if (file.exists() and file.stat().st_size>action['journal_size']
                        and last.get('verified_offset')==action['offset'] and last['i']==action['index']):
                        pending.unlink();continue
                    size=file.stat().st_size if file.exists() else 0
                    require(action['index']==i and action['journal_size']==size,'核对未完成操作与动作记录')
                    with LOG.open('rb') as stream:
                        stream.seek(action['offset']);tail=stream.read().decode('utf8','replace')
                    if 'screen_action' in action:
                        accepted=verified_screens.received(action['screen_action'],tail,verified_screens.screen())
                        spec=action['screen_action']
                        if spec['type']=='ack_event' and not accepted and not action.get('closed_preview'):
                            im=capture();prompt=region(im,(175,413,571,448))
                            if any('经由潘多拉魔盒变化的卡牌' in t for t,x,y in prompt):
                                action['closed_preview']=True;atomic(pending,action);perform(None,(746,327));time.sleep(.8);continue
                        if spec['type']=='ack_event' and action.get('closed_preview') and not accepted:
                            bs=verified_screens.screen()
                            accepted=any(t=='继续' and 195<x<265 and 398<y<440 for t,x,y in bs) and not any('变化的卡牌' in t for t,x,y in bs)
                        hand_prompts=[t for t,x,y in action['observed'] if y<132 and ('选择' in t and '消耗' in t or t=='选择一张牌使其免费。')] if 'screen_action' in action and spec['type']=='select' else []
                        if not accepted and hand_prompts and not action.get('confirmed'):
                            im=capture();mid=region(im,(350,150,450,184));header=region(im,(250,66,550,124))
                            body=''.join(t for t,_,_ in region(im,(349,239,459,291)))
                            card_matches=(any(t==choice.removeprefix('选 ') for t,x,y in mid) or
                                          (choice=='选 挑衅+' and any(t=='挑畔+' for t,_,_ in mid) and body=='获得7点格挡。给予2层易伤。') or
                                          (choice=='选 杂耍' and body=='将你在每回合打出的第三张攻击牌的复制品加入你的手牌。'))
                            if card_matches and any(t in hand_prompts for t,x,y in header):
                                action['confirmed']=True;atomic(pending,action);perform(None,(746,327));time.sleep(.7);continue
                        if not accepted and spec.get('transform') and not action.get('confirmed'):
                            im=capture();left=region(im,(232,135,344,181));prompt=region(im,(210,412,564,447))
                            if any(t==spec['title'] for t,x,y in left) and any('选择' in t and '变化' in t for t,x,y in prompt):
                                action['confirmed']=True;atomic(pending,action);perform(None,(746,327));time.sleep(.7);continue
                        if not accepted and spec.get('enchant') and not action.get('confirmed'):
                            im=capture()
                            lhs=region(im,(235,135,342,178));rhs=region(im,(449,135,559,178))
                            description=region(im,(448,246,568,302))
                            prompt=region(im,(210,412,564,447))
                            same_card=all(any(t==spec['title'] for t,x,y in words) for words in (lhs,rhs))
                            if not same_card and spec.get('id')=='HAILSTORM':
                                lines=region(im,(220,236,575,313))
                                titles=region(im,(223,120,574,190))
                                expected='在你的回合结束时，如果你有冰霜充能球，则对所有敌人造成6点伤害。'
                                same_card=all(any(t in ('冰雹风暴','冰電风暴') and abs(x-center)<20 for t,x,y in titles)
                                              and expected in ''.join(t for t,x,y in lines if abs(x-center)<27)
                                              for center in (290,512))
                            if same_card and any('附魔' in t for t,x,y in prompt) and any((spec.get('enchantment') or '完美契合') in t or (spec.get('enchantment')=='迅速' and '第一次打出时抽2张牌' in t) for t,x,y in description):
                                action['confirmed']=True;atomic(pending,action);perform(None,(746,327));time.sleep(.7);continue
                        if not accepted and spec['type']=='leave':
                            c.env.snapshot(3)
                            try:
                                c.step(i);next_frame=c.frame()
                                if next_frame['labels'] and next_frame['labels'][0].startswith('THE_ARCHITECT.dialogue.'):
                                    bs=verified_screens.screen()
                                    accepted=('ActChangeSynchronizer' in tail and any(t in verified_screens.ARCHITECT_BUTTONS and 35<x<340 and 342<y<429 for t,x,y in bs))
                                if next_frame['state']['d']==8:
                                    bs=verified_screens.screen()
                                    merchandise={zh(m[1]) for label in next_frame['labels'] if (m:=re.fullmatch(r'买 (\w+) \(\d+\)',label))}
                                    accepted=(not any('搜刮' in t for t,x,y in bs)
                                              and len({t for t,x,y in bs if 95<y<135 and t in merchandise})>=2)
                            finally:c.o=c.env.restore(3);c.env.drop(3)
                        if (not accepted and spec.get('target') and spec['type']=='use'
                                and time.time()-pending.stat().st_mtime>15 and 'using potion' not in tail
                                and not re.search('playing card|performing move|Embarking|MapVote',tail)):
                            move(80,120);ui.u.mouse_event(8,0,0,0,0);ui.u.mouse_event(16,0,0,0,0)
                            before=action['observed']
                            actual,_positions=inspect(f)
                            require(all(actual[k]==before[k] for k in ('hand','hp','gold','turn','block','energy'))
                                    and [r[2] for r in actual['enemies']]==[r[2] for r in before['enemies']],
                                    '复核投掷前的局面')
                            pots=[p[1] for p in f['state']['pot'] if vocab[p[0]]=='POTION.'+spec['id']]
                            require(len(pots)==1,'药水槽不唯一')
                            move(225+30*pots[0],24);time.sleep(.5)
                            require(any(t==zh(spec['id']) for t,x,y in region(capture(),(155,40,585,182))),'等候原药水槽')
                            with LOG.open('rb') as stream:
                                stream.seek(action['offset']);require(stream.read().decode('utf8','replace')==tail,'投掷期间日志有变化')
                            pending.unlink();continue
                        if not accepted and spec.get('remove') and not action.get('confirmed'):
                            im=capture()
                            preview=region(im,(342,136,458,181))
                            prompt=region(im,(215,411,560,449))
                            if any(t==spec['title'] for t,x,y in preview) and any('移除' in t for t,x,y in prompt):
                                action['confirmed']=True;atomic(pending,action)
                                perform(None,(746,327));time.sleep(.7);continue
                        bridge=spec['type']=='event' and spec['id'].startswith('SLIPPERY_BRIDGE.') and spec['id'].split('.options.')[-1].startswith('HOLD_ON_')
                        if spec['type']=='event':
                            c.env.snapshot(3)
                            try:
                                c.step(i);after_frame=c.frame();after=after_frame['state']['g']
                                if not accepted and spec['id'].endswith('.SMALL_CAPSULE') and after_frame['state']['d']==11:
                                    bs=verified_screens.screen()
                                    gained={name(r[0]) for r in after_frame['state']['rel']}-{name(r[0]) for r in f['state']['rel']}
                                    accepted=any('搜刮' in t for t,x,y in bs) and any(t in gained for t,x,y in bs if 305<x<490 and 145<y<315)
                                if not accepted and after_frame['state']['d']==5:
                                    bs=verified_screens.screen()
                                    items=[zh(label.split()[-1]) for label in after_frame['labels'] if label.startswith(('领 药水','领 遗物'))]
                                    accepted=bool(items) and any('搜刮' in t for t,x,y in bs) and all(any(t==item and 300<x<495 and 145<y<342 for t,x,y in bs) for item in items)
                                if not accepted and not bridge and after_frame['state']['d']==6:
                                    options=[title(after_frame,j) for j in range(len(after_frame['labels']))]
                                    bs=verified_screens.screen()
                                    seen=[t for t,x,y in bs if 175<x<775 and 132<y<433 and t in options]
                                    accepted=sorted(seen)==sorted(options) and sorted(options)!=sorted(spec['options'])
                                evidence=accepted or bridge
                                im=capture();hud=region(im,(49,7,205,43))
                                accepted=(evidence and any(t==f'{after[2]}/{after[3]}' for t,x,y in hud)
                                          and any(t==str(after[4]) and x>139 for t,x,y in hud))
                                if bridge:
                                    accepted=accepted and after[2]<f['state']['g'][2] and verified_screens.bridge_card_matches(after_frame,verified_screens.screen())
                            finally:
                                c.o=c.env.restore(3);c.env.drop(3)
                        if not accepted and spec.get('upgrade') and not action.get('confirmed'):
                            expected=spec['title'];im=capture()
                            left=region(im,(235,135,340,180));right=region(im,(445,135,557,180))
                            if not any(t==expected+'+' for t,x,y in right):
                                right.extend((t,x,y) for t,x,y in region(im,(225,120,568,190)) if 459<x<555 and 141<y<172)
                            matching=any(t==expected for t,x,y in left) and any(t==expected+'+' for t,x,y in right)
                            if not matching and expected=='挑衅':
                                a={t for t,_,_ in region(im,(224,249,348,298))};b={t for t,_,_ in region(im,(445,249,563,298))}
                                matching=(any(t in ('挑畔','挑衅') for t,_,_ in left) and any(t in ('挑畔+','挑衅+') for t,_,_ in right)
                                          and {'获得6点格挡。','给予1层易伤。'}<=a and {'获得7点格挡。','给予2层易伤。'}<=b)
                            if expected=='鞭打' and not matching:
                                def scourge(lines,rect,damage,up):
                                    return (any(t in {n+('+' if up else '') for n in ('鞭打','鞭便打','革便打')} for t,x,y in lines)
                                            and any(t==f'给予{damage}层灾厄。' for t,x,y in region(im,rect)))
                                matching=scourge(left,(223,181,335,270),13,False) and scourge(right,(444,181,556,270),16,True)
                            if matching:
                                action['confirmed']=True;atomic(pending,action)
                                perform(None,(746,327));time.sleep(.7);continue
                    else:
                        accepted=confirm(tail,action['card'],action['target'],action.get('enemy_name'))
                        if (not accepted and action['card'] and time.time()-pending.stat().st_mtime>12
                                and not re.search('playing card|performing move|using potion|MapVote|Embarking|has won',tail)):
                            # A lost mouse-up can leave the card raised without playing it.
                            # Only re-arm after the original pre-action state is observable twice.
                            ui.u.SetForegroundWindow(ui.window())
                            move(80,120)
                            ui.u.mouse_event(8,0,0,0,0);ui.u.mouse_event(16,0,0,0,0)
                            def comparable(board):
                                return (board['hand'],board['hp'],board['block'],board.get('gold'),board['energy'],
                                        board['turn'],[row[2] for row in board['enemies']])
                            expected=comparable(action['observed'])
                            for _ in range(2):
                                board,_positions=inspect(f)
                                require(comparable(board)==expected,'输入后局面尚未核对一致')
                            with LOG.open('rb') as stream:
                                stream.seek(action['offset'])
                                require(stream.read().decode('utf8','replace')==tail,'复核时客户端日志有变化')
                            with proof.with_suffix('.unregistered.jsonl').open('a',encoding='utf8') as fp:
                                print(json.dumps(action,ensure_ascii=False),file=fp)
                            pending.unlink();continue
                    require(accepted, '已发出一次输入，等待读取客户端回执')
                    if action.get('screen_action',{}).get('type') in ('architect_ack','auto_gold','auto_relic','open_map','open_chest','ack_event','open_shop','close_shop'):
                        with proof.open('a',encoding='utf8') as fp:print(json.dumps(dict(action,client_log=tail[:1200]),ensure_ascii=False),file=fp)
                        pending.unlink();continue
                    record=dict(i=i,raw=c.o.labels[i],actual=choice,suggest=choice,floor=state['floor'],source='strict client log',time=time.time(),verified_offset=action['offset'])
                    if action.get('screen_action',{}).get('type')=='map':
                        from verified_map import confirmed_player
                        spec=action['screen_action']
                        player=confirmed_player(spec['col'],spec['row'])
                        require(player is not None,'等待游戏保存已确认的房间入口')
                        c.env._proc.send(dict(op='room_player',player=player))
                        if json.loads(c.env._proc.recv()):record['room_player']=player
                    with file.open('a',encoding='utf8') as fp:print(json.dumps(record,ensure_ascii=False),file=fp)
                    with proof.open('a',encoding='utf8') as fp:print(json.dumps(dict(action,client_log=tail[:1200]),ensure_ascii=False),file=fp)
                    c.step(i);pending.unlink();time.sleep(.55);continue
                require(list(START.finditer(LOG.read_text(encoding='utf8',errors='replace')))[-1].groups()==(role,asc,seed),'活动对局已改变')
                ui.u.SetForegroundWindow(ui.window())
                offset=LOG.stat().st_size
                if f['state']['d']!=1:
                    move(80,120);time.sleep(.3)
                    bs=verified_screens.screen()
                    if (f['labels'][i].startswith('丢弃 ') or f['labels'][i]=='用 BLOOD_POTION') and not verified_screens.auto_gold(f,bs):
                        discard=f['labels'][i].startswith('丢弃 ')
                        ident=f['labels'][i].split()[1]
                        slots=model_potion_slots(c,f,ident)
                        require(len(slots)==1 and any(t==str(f['state']['g'][4]) and 140<x<210 and y<40 for t,x,y in bs)
                                and any(t==f"{f['state']['g'][2]}/{f['state']['g'][3]}" and y<40 for t,x,y in bs),'核对药水槽和角色状态')
                        source=(225+30*slots[0],24)
                        move(*source);time.sleep(.55)
                        require(potion_visible(ident),'药水名称不同步')
                        perform(None,source);time.sleep(.5)
                        verbs=('丢弃','扔掉') if discard else ('使用','饮用','喝下')
                        buttons=[(x,y) for t,x,y in verified_screens.screen() if t in verbs and abs(x-source[0])<90 and y<165]
                        require(len(buttons)==1,'药水操作按钮未核对')
                        atomic(pending,dict(index=int(i),journal_size=file.stat().st_size,choice=choice,screen_action=dict(type='discard' if discard else 'use',id=ident),observed=bs,offset=offset))
                        perform(None,buttons[0]);time.sleep(.8);continue
                    if f['state']['d']==11 and not any(t=='图例' for t,x,y in bs) and proof.exists():
                        from verified_map import confirmed_player
                        coords=re.match(r'→ \((\d+),(\d+)\)',f['labels'][i])
                        prev=json.loads(proof.read_text(encoding='utf8').splitlines()[-1])
                        if coords and prev.get('screen_action',{}).get('type') in ('leave','open_map','ack_event'):
                            spec=dict(type='map',col=int(coords[1]),row=int(coords[2]))
                            with LOG.open('rb') as stream:
                                stream.seek(prev['offset']);tail=stream.read().decode('utf8','replace')
                            if verified_screens.received(spec,tail,bs) and confirmed_player(spec['col'],spec['row']):
                                atomic(pending,dict(index=int(i),journal_size=file.stat().st_size,choice=choice,screen_action=spec,observed=bs,offset=prev['offset'],already_on_client=True))
                                continue
                    declined=any(r.get('verified_offset') is not None and r.get('floor')==state['floor'] and r.get('raw')=='Skip' for r in map(json.loads,file.read_text(encoding='utf8').splitlines())) if file.exists() else False
                    selected=verified_screens.auto_gold(f,bs) or verified_screens.choose(f,bs,declined,verified_screens.skipped_reward_rows(proof))
                    require(selected is not None,'未能从当前界面唯一定位模型选项：'+choice)
                    end,receipt=selected
                    move(80,120);time.sleep(.32)
                    fresh=verified_screens.screen()
                    reread=verified_screens.auto_gold(f,fresh) or verified_screens.choose(f,fresh,declined,verified_screens.skipped_reward_rows(proof))
                    require(reread and reread[1]==receipt and max(abs(a-b) for a,b in zip(reread[0],end))<4,'界面选项位置已改变')
                    atomic(pending,dict(index=int(i),journal_size=file.stat().st_size if file.exists() else 0,choice=choice,screen_action=receipt,observed=bs,offset=offset))
                    perform(None,end);time.sleep(.8);continue
                actual,loc=inspect(f)
                raw=c.o.labels[i]
                if raw.startswith(('用 ','丢弃 ')):
                    ident=raw.split()[1]
                    slots=model_potion_slots(c,f,ident)
                    require(len(slots)==1,'需唯一识别药水槽位')
                    source=(225+30*slots[0],24)
                    move(*source);time.sleep(.5)
                    if not potion_visible(ident) and sum(vocab[p[0]]=='POTION.'+ident for p in f['state']['pot'])==1:
                        source=(source[0]+16,24)
                        move(*source);time.sleep(.5)
                    require(potion_visible(ident),'药水名称不同步')
                    discard=raw.startswith('丢弃 ')
                    targeted=not discard and ' → ' in raw and '→ 自己' not in raw
                    slot=f['targets'][i]
                    require(not targeted or slot in loc,'缺少投掷目标的血条')
                    perform(None,source);time.sleep(.45)
                    choices=[(x,y) for t,x,y in verified_screens.screen() if re.fullmatch('丢弃|扔掉' if discard else '使用|饮用|喝下|投掷|扔出',t) and abs(x-source[0])<120 and y<165]
                    require(len(choices)==1,'药水菜单尚未识别')
                    spec=dict(type='discard' if discard else 'use',id=ident)
                    if targeted:
                        capture().resize((800,450)).save(ui.D/'last-potion-menu.png')
                        perform(None,choices[0])
                        time.sleep(.4)
                        x,y,hp=loc[slot];move(x,y-28);time.sleep(.5)
                        im=capture();words=region(im,(x-62,y-9,x+62,y+23))
                        im.resize((800,450)).save(ui.D/'last-potion-aim.png')
                        expected=name(next(e['n'] for e in f['state']['en'] if str(e['s'])==slot))
                        if expected.startswith('DECIMILLIPEDE_SEGMENT_'):expected=zh('DECIMILLIPEDE_SEGMENT')
                        line=''.join(t for px,t in sorted((px,t) for t,px,py in words if abs(py-(y+11))<4 and abs(px-x)<52))
                        norm=lambda t:t.replace('（','(').replace('）',')')
                        require(any(t==hp and abs(px-x)<12 for t,px,py in words)
                                and (norm(line)==norm(expected) or highlighted_enemy(im,x,y)),
                                '投掷瞄准未核实：'+str(words))
                        spec.update(target=slot,enemy=expected)
                        choices=[(x,y-28)]
                    atomic(pending,dict(index=int(i),journal_size=file.stat().st_size,choice=choice,screen_action=spec,observed=actual,offset=offset))
                    perform(None,choices[0]);time.sleep(.75);continue
                start,end,card,target=plan_action(c,f,actual,loc)
                if start:
                    slot=min(range(len(actual['hand'])),key=lambda j:abs(hand_point(j,len(actual['hand']))-start[0]))
                    require(hover_title(start[0],actual['hand'][slot]),'出手前牌名复核失败')
                with LOG.open('rb') as stream:
                    stream.seek(offset);new=stream.read().decode('utf8','replace')
                require(not re.search('playing card|performing move|chose cards|using potion|MapVote|Embarking',new),'读数期间游戏状态变化')
                action=dict(index=int(i),journal_size=file.stat().st_size,choice=choice,card=card,target=target,observed=actual,offset=LOG.stat().st_size)
                enemy_name=next((name(e['n']) for e in f['state']['en'] if str(e['s'])==target),None)
                if enemy_name in ('DECIMILLIPEDE_SEGMENT_FRONT','DECIMILLIPEDE_SEGMENT_MIDDLE','DECIMILLIPEDE_SEGMENT_BACK'):
                    enemy_name=zh('DECIMILLIPEDE_SEGMENT')
                require(not target or enemy_name,'缺少目标名称')
                action['enemy_name']=enemy_name
                atomic(pending,action)
                try:
                    perform(start,end,enemy_name)
                except Unreadable as exc:
                    if '已将牌拖回手牌' in str(exc):
                        time.sleep(.4)
                        with LOG.open('rb') as stream:
                            stream.seek(action['offset'])
                            if not PLAY.search(stream.read().decode('utf8','replace')):pending.unlink()
                    raise
                atomic(status,dict(state,reason='verifying'))
                time.sleep(.9)
            except (Unreadable, ValueError, RuntimeError) as e:
                if not isinstance(e,Unreadable):
                    if str(e) not in ('游戏窗口不可见','没有收到窗口画面','game minimized','game unavailable'):
                        raise
                    atomic(status,dict(state,reason='rereading',detail=str(e)))
                    time.sleep(2)
                    continue
                atomic(status,dict(state,reason='rereading',detail=str(e)))
                if not pending.exists() and f['state']['d']==1 and ui.u.GetForegroundWindow()==ui.window().value:
                    # Cancel a lingering targeting arrow before observing the fan again.
                    move(80,120);ui.u.mouse_event(8,0,0,0,0);ui.u.mouse_event(16,0,0,0,0)
                time.sleep(1.1)
    finally:c.env.close()

if __name__=='__main__':main()


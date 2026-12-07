def mapnode(im,col,row):
    a=np.asarray(im);x0=202+61*col
    mask=((a.max(axis=2)<148)|((a.min(axis=2)<85)&(a.max(axis=2)<224))).astype('uint8')
    mask[:48]=0;mask[330:]=0;mask[:,:165]=0;mask[:,630:]=0
    candidates=[]
    for x,y,w,h,area in cv2.connectedComponentsWithStats(mask)[2][1:]:
        cx=x+w//2;cy=y+h//2
        if 9<w<90 and 10<h<85 and area>65 and abs(cx-x0)<29:
            candidates.append((cx,cy))
    return min(candidates,key=lambda p:p[1]) if candidates else None

def extra(i,s,kind,pos):
 ui.window()
 if kind==5:ui.send(82,105);time.sleep(.25)
 bs=boxes()
 proceed=find(bs,'^继续','^前进','^离开','^确认','^完成')
 if kind==10 and re.fullmatch(r'[大小] \(\d+,\d+\)',s):
    tool=find(bs,s[0]+'幅占卜')
    if not tool:return False
    click(tool)
    col,row=map(int,re.findall(r'\d+',s))
    ui.send(84,97);time.sleep(.2)
    before=np.asarray(ui.shot())[130:405,176:462].astype(float)
    click((201+23.8*col,149+23.8*row));ui.send(84,97);time.sleep(.55)
    after=np.asarray(ui.shot())[130:405,176:462].astype(float)
    if np.abs(after-before).mean()>.8:
        commit(i,'crystal board changed');return True
    return False
 if kind==5 and find(bs,'结束第') and not find(bs,'搜刮','^跳过$'):
    enemies=[(int(t.split('/')[0]),x,y-26) for t,x,y in bs if x>300 and 240<y<350 and re.fullmatch(r'\d+/\d+',t)]
    if not enemies:
        enemies=[(int(t.split('/')[0]),round(a*800),round(b*450)-26) for t,a,b in read(ui.shot().resize((1600,900)),'boxes') if a>.36 and .53<b<.78 and re.fullmatch(r'\d+/\d+',t)]
    if not enemies:return False
    hp,x,y=min(enemies)
    cards=[(a,b) for t,a,b in bs if 357<b<407 and ('打击' in t or '射击' in t)]
    if not cards:cards=[(a,b) for t,a,b in bs if b>408 and t=='攻击']
    for a,b in cards:
        ui.drag(a,min(b+10,430),x,y)
        if waitlog(pos,'playing card',1.2):return True
    click(find(bs,'结束第'))
    return bool(waitlog(pos,'performing move|won against|has died',4))
 if kind==8:
    if s=='离开':
        if proceed:click(proceed);commit(i,'shop exit');return True
        click((48,329))
        if find(boxes(),'前进','离开','图例'):commit(i,'shop closed')
        return True
    if proceed:click((548,265));return True
    if s.startswith('买 '):
        cost=int(re.search(r'\((\d+)\)',s)[1]);gold=f['state']['g'][4]
        def visible_gold():
            im=capture();w,h=im.size
            values=[int(t) for t,_,_ in read(im.crop((.184*w,0,.246*w,.091*h)),'boxes') if t.isdecimal()]
            return values[0] if len(values)==1 else None
        before_gold=visible_gold()
        if before_gold is not None and before_gold<cost and '离开' in c.o.labels:
            return extra(c.o.labels.index('离开'),'离开',kind,pos)
        pt=None
        if '删牌' in s:pt=(603,309)
        items=f['state'].get('shop',{}).get('it',[])
        coords=[(191+104*j,153) for j in range(5)]+[(198,308),(307,308),(400,285),(461,285),(521,285),(400,350),(461,350),(521,350)]
        for j,it in enumerate(items):
            raw=c.o.extra['shop']['items'][j]
            if str(raw.get('id')).split('.')[-1]==s.split()[1] and j<len(coords):pt=coords[j]
        if s.startswith('买 FAKE_'):
            order=[(426,110),(534,141),(375,229),(480,254),(610,226),(409,366)]
            shelf=(c.o.extra or {}).get('shop',{}).get('items',[])
            pt=next((xy for raw,xy in zip(shelf,order) if str(raw.get('id')).split('.')[-1]==s.split()[1]),None)
        if not pt:
            pts=[(x,y-24) for t,x,y in bs if t.strip('@©')==str(cost) and y>100]
            if len(pts)==1:pt=pts[0]
        if pt:
            pre=capture();w,h=pre.size
            before=read(pre.crop((int(w*.218),0,int(w*.258),int(h*.098))),True)
            click(pt);ui.send(80,200)
            after=boxes()
            hud=capture();w,h=hud.size
            balance=read(hud.crop((int(w*.21),0,int(w*.27),int(h*.105))),True)
            diff=any(int(a)-int(b)==cost for a in re.findall(r'\d+',str(before)) for b in re.findall(r'\d+',str(balance)))
            if s.startswith('买 FAKE_'):
                def price_visible(rows):
                    return any(t.strip('@©')==str(cost) and abs(x-pt[0])<45 and 0<y-pt[1]<70 for t,x,y in rows)
                diff=diff or (price_visible(bs) and not price_visible(after))
            if (before_gold is not None and visible_gold()==before_gold-cost) or diff or ('删牌' in s and find(after,'移除')) or str(gold-cost) in balance or any(t==str(gold-cost) and y<50 for t,x,y in after):
                commit(i,'shop screen');return True
    return False
 if s.startswith(('丢弃 ','用 ')):
    ident=s.split()[1]
    slot=next((p[1] for p in f['state']['pot'] if vocab[p[0]].endswith('.'+ident)),None)
    if slot is None:return False
    discard=s.startswith('丢弃')
    pat='丢弃|扔掉' if discard else '使用|饮用|投掷|喝下'
    pt=find(bs,pat)
    if not pt:
        click((225+30*slot,24));pt=find(boxes(),pat)
    if pt:
        click(pt)
        if not discard and ' → ' in s and '自己' not in s:
            es=[str(e['s']) for e in f['state']['en'] if e['al']]
            pts=dict(zip(es,healthbars(es)))
            if f['targets'][i] in pts:click(pts[f['targets'][i]])
        if waitlog(pos,'(discarding|using) potion',1):commit(i,'potion log');return True
    return False
 gold=find(bs,r'\d+\s*金[币钱]')
 if kind in (5,11) and gold and gold[1]>90:
    click(gold);return True
 if kind==11:
    if not find(bs,'图例') and len([1 for t,x,y in bs if t in ('攻击','技能','能力')])>=2:
        click((48,328));return True
    if find(bs,'图例'):
        col,row=map(int,re.search(r'\((\d+),(\d+)\)',s).groups())
        im=ui.shot(); pt=mapnode(im,col,row)
        if row==0:pt=(400,314)
        elif pt is None or abs(pt[1]-225)>32:
            pt=(202+61*col,225)
        if pt:
            click(pt);tail=waitlog(pos,'MapVote',1)
            if tail:
                coord=re.search(r'coord: \((\d+), (\d+)\)',tail)
                actual=next(j for j,x in enumerate(c.o.labels) if f'({coord[1]},{coord[2]})' in x)
                commit(actual,'MapVote '+coord[0]);time.sleep(1.4);return True
    elif proceed:
        loot=find(bs,'搜刮')
        if loot:
            items=[(x,y) for t,x,y in bs if 290<x<490 and 155<y<285 and len(t)>1]
            if items:click(items[0]);return True
        click(proceed);return True
    elif not any(y>90 for _,x,y in bs):click((400,244));return True
    elif find(bs,'里面有什么'):click((400,220));return True
    elif find(bs,'搜刮'):click((394,180));return True
 if kind==6:
    pt=find(bs,'^'+re.escape(title(f,i))+'$')
    if pt:click(pt);commit(i,'event click');return True
 if kind==5:
    if find(bs,'^前进$') and not find(bs,'搜刮','跳过') and '离开' in c.o.labels:
        commit(c.o.labels.index('离开'),'client proceed visible');return True
    if 'SpecialCardReward' in s:
        pt=find(bs,'被偷走')
        if pt:
            click(pt)
            if waitlog(pos,'from special card reward',1):commit(i,'returned card');return True
    if s=='离开':
        pt=proceed or find(bs,'跳过')
        if pt:click(pt);commit(i,'exit');return True
        if find(bs,'图例'):commit(i,'map visible');return True
    elif s=='领 卡牌奖励':
        if proceed and not find(bs,'搜刮') and '离开' in c.o.labels:
            commit(c.o.labels.index('离开'),'client reward panel already closed');return True
        pts=[(x,y) for t,x,y in bs if re.search('添加.*牌|选择.*牌|卡牌奖励|获得.*卡牌',t) and y>140]
        slot=c.o.labels[:i].count(s)
        if len(pts)==1 and slot: i=c.o.labels.index(s);slot=0
        pt=pts[slot] if slot<len(pts) else None
        if pt:
            click(pt)
            if waitlog(pos,'selected card reward',1):commit(i,'reward log');return True
    elif s.startswith(('领 药水','领 遗物')):
        pt=find(bs,re.escape(zh(s.split()[-1])))
        if not pt and find(bs,'搜刮'):
            if '领 卡牌奖励' in c.o.labels and find(bs,'添加.*牌|选择.*牌|卡牌奖励'):
                j=c.o.labels.index('领 卡牌奖励');return extra(j,c.o.labels[j],kind,pos)
            if '领 卡牌奖励' not in c.o.labels and find(bs,'添加.*牌|选择.*牌|卡牌奖励') and '离开' in c.o.labels:
                j=c.o.labels.index('离开');return extra(j,c.o.labels[j],kind,pos)
            if find(bs,'跳过') and not any(300<x<480 and 153<y<303 for _,x,y in bs) and '离开' in c.o.labels:
                j=c.o.labels.index('离开');return extra(j,c.o.labels[j],kind,pos)
            if '领 卡牌奖励' not in c.o.labels and '离开' in c.o.labels:
                j=c.o.labels.index('离开');return extra(j,c.o.labels[j],kind,pos)
        if pt:
            click(pt)
            if waitlog(pos,'obtained',1):commit(i,'item log');return True
 if kind==3:
    if find(bs,'搜刮'):
        items=[(x,y) for t,x,y in bs if 315<x<480 and 154<y<280 and len(t)>1]
        if items:click(items[0]);return True
    if s=='Skip':
        pt=find(bs,'跳过')
        if pt:click(pt);commit(i,'skip click');return True
    if s.startswith('拿 ') and find(bs,'跳过'):
        cards=[x for x in c.o.labels if x.startswith('拿 ')]
        pt=(400+100*(cards.index(s)-(len(cards)-1)/2),225)
        click(pt)
        tail=waitlog(pos,'obtained CARD',1)
        if tail:
            name=re.search(r'obtained CARD\.(\w+)',tail)[1]
            actual=next((j for j,x in enumerate(c.o.labels) if x=='拿 '+name),None)
            if actual is None:commit(c.o.labels.index('Skip'),'observed reward outside mirror candidates',name)
            else:commit(actual,'card log '+name)
            return True
 if kind==7:
    pt=find(bs,title(f,i))
    if pt:click((pt[0],pt[1]-35));commit(i,'campfire');return True
 if kind==2:
    if find(bs,'选择2张牌') and len(set(c.o.labels))==1 and s.startswith('选 '):
        want=zh(s[2:]);points=sorted((x,y) for t,x,y in bs if t==want and 95<y<278)
        if len(points)>=2:
            for p in points[:2]:click(p)
            if not waitlog(pos,'chose cards',.6):click((746,327))
            tail=waitlog(pos,'chose cards',1.3)
            match=re.search(r'chose cards \[([^\]]*)\]',tail or '')
            if match and [x.strip() for x in match[1].split(',')]==[s[2:]]*2:
                commit(i,'client selected pair');f.update(c.frame())
                j=next(k for k,label in enumerate(c.o.labels) if label==s)
                commit(j,'client selected pair');return True
        return False
    if find(bs,'^选择一张牌$') and s.startswith('选 '):
        options=[z for z in c.o.labels if z.startswith('选 ')]
        want=zh(s[2:]);p=find(bs,'^'+re.escape(want)+'$')
        if not p and len(options) in (2,3):p=(400+133*(options.index(s)-(len(options)-1)/2),230)
        if p:
            click(p)
            tail=waitlog(pos,'chose cards',1.8)
            if tail:
                match=re.search(r'chose cards \[(\w+)\]',tail)
                if match and '选 '+match[1] in c.o.labels:
                    commit(c.o.labels.index('选 '+match[1]),'choice verified by card id');return True
        return False
    if '确认' in c.o.labels and file.exists():
        last=json.loads(file.read_text(encoding='utf8').splitlines()[-1])
        if last['source'] in ('hand selection','hand selection confirm') and find(bs,'结束第') and not find(bs,'确认','选择要'):
            commit(c.o.labels.index('确认'),'client finished hand selection');return True
    grid_visible=sum(t in ('攻击','技能','能力','状态','诅咒') and y<335 for t,x,y in bs)>=2
    if find(bs,'结束第') and not grid_visible and not find(bs,'^跳过$') and s.startswith('选 '):
        try:j,n=handidx(i)
        except ValueError:j,n=i,len(c.o.labels)
        click((400+(j-(n-1)/2)*min(72,410/max(n-1,1)),418))
        if waitlog(pos,'chose cards',.7):commit(i,'hand selection');return True
        pt=(748,328)
        if pt:
            click(pt)
            if waitlog(pos,'chose cards',.7):commit(i,'hand selection confirm');return True
        return False
    wanted=title(f,i).removeprefix('选 ').replace(' ','')
    pt=next(((x,y) for t,x,y in bs if t.replace(' ','')==wanted and y<338),None)
    if not pt:pt=find(bs,'^'+re.escape(zh(s.removeprefix('选 ')))+r'\+?$')
    if not pt:
        h=ui.window()
        last=(sum(z.startswith('选 ') for z in c.o.labels)-1)//5;row=i//5
        if row>=last-1:
            ui.drag(748,94,748,395);time.sleep(.4)
            bs2=boxes();pt=find(bs2,'^'+re.escape(zh(s.removeprefix('选 ')))+r'\+?$') or (170+110*(i%5),273-(last-row)*154)
            click(pt);click((748,328))
            if 'chose cards' in log()[pos:]:commit(i,'deck selection');return True
        ui.send(410,212)
        for _ in range(3):ui.u.mouse_event(0x800,0,0,-120,0);time.sleep(.1)
        time.sleep(.5);pt=find(boxes(),'^'+re.escape(zh(s.removeprefix('选 ')))+r'\+?$')
    if pt:
        click(pt)
        if 'chose cards' not in log()[pos:]:
            ok=find(boxes(),'^确认','^选择$','^升级$') or (748,328)
            if ok:click(ok)
        if 'chose cards' in log()[pos:]:commit(i,'selection log');return True
 return False
import importlib
importlib.reload(ui)
def healthbars(enemies):
    if set(locations)==set(enemies):return [locations[s] for s in enemies]
    im=capture();w,h=im.size
    crop=im.crop((int(.36*w),int(.44*h),w,int(.78*h)))
    bb=sorted((int(288+512*x),int(198+153*y)-22) for s,x,y in read(crop,'boxes') if re.search(r'\d+/\d+',s))
    if len(bb)!=len(enemies):
        scene=ui.shot()
        bb=sorted((round(x*800),round(y*450)-25) for s,x,y in read(scene.resize((1600,900)),'boxes') if x>.36 and .44<y<.78 and re.search(r'\d+/\d+',s))
        if len(bb)!=len(enemies):
            bb=bars(scene)
    return bb



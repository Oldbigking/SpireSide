from resume import *
from coach import describe,np
from history import History,infer
from shopvision import Watch,EventWatch,Buttons,price
from collections import defaultdict
import event_sync as sync
from sts2rl.greedy import equivalence_classes
journal=D/(seed+'-follow.jsonl')
def parse(line):
    if 'Continuing Standard run' in line:return ('reload',None)
    cards=sync.chosen(line)
    if cards is not None and len(cards)!=1:return ('group',cards)
    if cards:return ('choose','选 '+cards[0])
    if 'has won against encounter' in line:return ('won','胜利')
    if 'from special card reward' in line:return ('special','SpecialCardReward')
    m=re.search(r'Player 1 (discarding|discarded|using|used) potion (?:POTION\.)?(\w+)',line)
    if m:return ('potion',('丢弃 ' if m[1].startswith('discard') else '用 ')+m[2])
    if START.search(line):return ('stop','新局')
    m=PLAY.search(line)
    if m:return ('play',m)
    m=re.search(r'MapVote .*coord: \((\d+), (\d+)\)',line)
    if m:return ('map',f'({m[1]},{m[2]})')
    if 'performing move' in line:return ('end','结束回合')
    if 'selected card reward' in line:return ('reward','卡牌奖励')
    m=re.search(r'obtained (CARD|POTION|RELIC)\.(\w+) from .*reward',line)
    if m:return ('get',m[2])
    if re.search('skipped.*card reward',line,re.I):return ('skip','Skip')
    m=re.search(r'Player 1 chose cards \[(\w+)\]',line)
    if m:return ('choose','选 '+m[1])
    if re.search('Player 1 (chose cards|using potion|used potion|discarded potion)',line):return ('manual',line.strip())
events=json.loads((D/"game/res/localization/zhs/events.json").read_bytes())
def title(f,i):
    if f['labels'][i]=='领 SpecialCardReward':return '领取特殊卡牌奖励'
    if f['labels'][i] in ('HEAL','SMITH'):return {'HEAL':'休息','SMITH':'锻造'}[f['labels'][i]]
    k=f["labels"][i]+".title"
    if k in events:
        t=events[k];obj=f['state']['c'][i][2]
        if obj and obj[0] in (5,6):
            item=name(obj[1])
            t=t.replace('{Relic}',item).replace('{Potion}',item)
            if '{Rarity}' in t:
                slots=[p[1]+1 for p in f['state'].get('pot',[]) if p[0]==obj[1]]
                t='放入'+item+(f'（槽{slots[0]}）' if len(slots)==1 else f'（选项{i+1}）')
        return t.replace('{Gold}','指定数量的')
    x=label(f,i).replace("DECIMILLIPEDE_SEGMENT_FRONT","残杀千足虫·前段").replace("DECIMILLIPEDE_SEGMENT_MIDDLE","残杀千足虫·中段").replace("DECIMILLIPEDE_SEGMENT_BACK","残杀千足虫·后段")
    card=f['state']['c'][i][1]
    if card and card[0]==4 and card[3]>0:
        left,sep,right=x.partition(' → ')
        if not left.endswith('+'):x=left+'+'*card[3]+sep+right
    for a,b in [('Skip','跳过'),('Monster','普通战斗'),('Unknown','问号'),('Elite','精英'),('RestSite','篝火'),('Shop','商店'),('Treasure','宝箱')]:x=x.replace(a,b)
    return x
def plan(c,f):
    initial=set(f['labels'])
    shop=any(s.startswith('买 ') for s in initial)
    box=sum(s.startswith('领 遗物 ') for s in initial)>=2
    exiting=f['labels'][f['best']] in ('离开','Skip')
    if not(shop or box or exiting):return []
    original=c.o
    c.env.snapshot(7)
    steps=[];seen=set();removal=False
    try:
        for _ in range(18):
            labels=c.o.labels
            if not labels or c.o.done:break
            if not set(labels)<=initial and not (removal and all(s.startswith('选 ') for s in labels)):
                steps.append('新界面出现后重算');break
            f=c.frame();i=f['best'];s=labels[i]
            if s in seen:break
            seen.add(s);steps.append(title(f,i))
            if s=='离开' or s=='Skip':
                c.step(i)
                if s=='Skip' and c.o.labels==['离开']:c.step(0)
                if c.o.labels and all(x.startswith('→ (') for x in c.o.labels):
                    route=c.frame();steps.append('路线 '+title(route,route['best']))
                break
            if shop and s.startswith('买 ') and not s.startswith('买 删牌') and any(vocab[x[0]]=='RELIC.THE_COURIER' for x in f['state'].get('rel',[])):
                steps.append('补货后重算');break
            if shop and s.startswith('买 ') and 'RELIC.'+s.split()[1] in vocab:
                steps.append('遗物生效后重算');break
            removal=s.startswith('买 删牌')
            c.step(i)
            if box and not any(x.startswith('领 遗物 ') for x in c.o.labels):break
    finally:
        c.o=c.env.restore(7);c.env.drop(7)
        if c.o.labels!=original.labels or not np.array_equal(c.o.tok_feats,original.tok_feats):raise ValueError('计划预览恢复失败')
    return steps

def outcomes(c,ids,end=False):
    # Only after a logged play, to identify which physical copy was used.
    c.env.snapshot()
    result={}
    try:
        for i in ids:
            c.o=c.env.restore();c.step(i)
            if end:
                if '结束回合' not in c.o.labels:continue
                c.step(c.o.labels.index('结束回合'))
            s=describe(c.o,0,np.zeros(c.o.num_actions))
            result[i]={str(e['hp'])+'/'+str(e['m']) for e in s.get('en',[]) if e['hp']>0}
            result[i].add('block:'+str(s.get('pl',{}).get('b',0)))
    finally:c.o=c.env.restore();c.env.drop()
    return result
def distinguish(result,lines):
    visible=set(lines)
    if not any(x.startswith('block:') for x in visible):
        result={i:{x for x in hp if not x.startswith('block:')} for i,hp in result.items()}
    candidates=[i for i,hp in result.items() if hp and hp<=visible]
    if len(candidates)==1:return candidates[0]
def rows():
    if not journal.exists():return []
    return [r for line in journal.read_text(encoding='utf8').splitlines() for obj in [json.loads(line)] for r in obj.get('batch',[obj])]
def replay_rows(c,records):
    used=defaultdict(list);visual=defaultdict(list)
    for row in records:
        if row['i'] is None:continue
        f=dict(labels=c.o.labels,state=describe(c.o,0,np.zeros(c.o.num_actions)))
        i=row['i'];raw=c.o.labels[i]
        if 'raw' in row:ok=raw==row['raw'] and title(f,i)==row['actual']
        else:ok=row['actual'] in (title(f,i),label(f,i),events.get(raw+'.title'))
        if not ok:raise ValueError('助手记录与回放不符')
        floor=f['state']['g'][1];used[floor].append(raw)
        if row['source']=='shop vision':visual[floor].append(raw)
        c.step(i)
    return used,visual
class Follow:
    def __init__(self,r,c):
        self.history=History(seed);self.used=defaultdict(list)
        self.vision=Watch();self.visual=defaultdict(list)
        self.eventvision=EventWatch()
        self.buttons=Buttons()
        self.check=None;self.job=None
        self.r=r;self.c=c;self.enemy=False;self.done=False;self.block=None
        lines=self.lines()
        start=next(i for i,l in enumerate(lines) if START.search(l) and seed in l)
        self.n=start+1 if '--from-start' in sys.argv else next(i+1 for i in range(start,len(lines)) if 'selected card reward' in lines[i])
        records=rows();self.used,self.visual=replay_rows(c,records)
        if records:self.n=records[-1]['cursor'];self.enemy=records[-1]['enemy']
        self.generation=0;self.batch=None
        self.partial=defaultdict(int)
        for row in records:
            if row['source']=='partial selection':self.partial[row['cursor']]+=1
        self.gridcal=None
        calibration=D/'crystal-grid.json'
        if calibration.exists():
            try:
                self.gridcal=sync.validate_grid(json.loads(calibration.read_bytes()))
            except (ValueError,TypeError,KeyError):pass
        r.title('塔侧 SpireSide · 本局跟随');r.attributes('-topmost',True)
        self.draw();self.poll();self.mouse()
    def mouse(self):
        if not self.done:
            self.buttons.mouse()
            self.r.after(24 if self.buttons.active else 160,self.mouse)
    def lines(self):return LOG.read_text(encoding='utf8',errors='replace').split('\n')[:-1]
    def draw(self):
        from compact import card

        if self.c.o.done:self.done=True
        if self.done:
            (D/"current.json").write_text(json.dumps(dict(done=True,block=self.block)),encoding='utf8')
            card(self.r,self.block or '对局结束',[],None,[],self.manual);return
        self.f=f=self.c.frame()
        (D/"current.json").write_text(json.dumps(dict(labels=f["labels"],targets=f["targets"],choices=[title(f,i) for i in range(len(f["labels"]))],best=title(f,f["best"]),summary=summary(f["state"]),block=self.block),ensure_ascii=False),encoding="utf8")

        choices=[title(f,i) for i in range(len(f['labels']))]
        menu=[x if choices.count(x)==1 else f'{x}（候选 {i+1}）' for i,x in enumerate(choices)]
        card(self.r,title(f,f['best']).replace(" #C{Count}",""),[] if self.block else plan(self.c,f),self.block,menu,self.manual)
    def manual(self,i):
        try:
            if self.block and self.event[0]=='selection' and i is not None:
                cards=self.event[1]
                if not cards or self.f['labels'][i]!='选 '+cards[0]:return
                self.block=None
                if len(cards)>1:
                    self.partial[self.n]+=1;self.step(i,'partial selection')
                else:
                    self.n+=1;self.step(i,'manual')
                    if '确认' in self.c.o.labels:self.step(self.c.o.labels.index('确认'),'group confirmation')
                return
            consume=self.block and (i is None or self.event[0]=='manual' or i in self.ids)
            self.block=None
            if consume:self.n+=1
            self.step(i,'manual')
        except Exception as e:self.fail(e)
    def step(self,i,source):
        f=self.f
        row=dict(time=time.time(),i=i,cursor=self.n,source=source,actual=title(f,i) if i is not None else None,suggest=title(f,f['best']),before=summary(f['state']),target=f['targets'][i] if i is not None else None,recommended_target=f['targets'][f['best']],enemies=f['state'].get('en',[]))
        if i is not None:
            self.enemy=f['labels'][i]=='结束回合'
            self.used[f['state']['g'][1]].append(f['labels'][i])
            if source=='shop vision':self.visual[f['state']['g'][1]].append(f['labels'][i])
            self.c.step(i)
        row['enemy']=self.enemy
        row.update(raw=f['labels'][i] if i is not None else None,act=f['state']['g'][0],floor=f['state']['g'][1])
        self.generation+=1
        if self.batch is not None:
            self.batch.append(row)
            if not self.c.o.done:self.f=self.c.frame()
            return
        with journal.open('a',encoding='utf8') as fp:fp.write(json.dumps(row,ensure_ascii=False)+'\n')
        self.draw()
    def group(self,path,line):
        self.batch=[];self.n+=1
        try:
            for i in path:self.step(i,line)
            with journal.open('a',encoding='utf8') as fp:fp.write(json.dumps(dict(batch=self.batch),ensure_ascii=False)+'\n')
        finally:self.batch=None
        self.draw()
    def reload_room(self,cursor):
        records=sync.rewind(rows(),cursor,seed,self.history.save)
        if records is None:raise ValueError('读档房间无法核对，已停止推进')
        other=restore()
        try:
            used,visual=replay_rows(other,records)
            sync.replace_journal(journal,records)
        except Exception:
            other.env.close();raise
        self.c.env.close();self.c.__dict__.update(other.__dict__)
        self.used=used;self.visual=visual;self.n=cursor;self.enemy=False;self.block=None
        self.generation+=1;self.check=None;self.job=None
        self.partial.clear()
        (D/(seed+'-confirmed.txt')).unlink(missing_ok=True)
        self.buttons.key=None;self.vision.key=None;self.eventvision.key=None
        self.draw()
    def fail(self,e):
        self.done=True;self.block='暂停 '+str(e);self.draw()
    def poll(self):
        try:
            marker=D/'refresh-follow'
            if marker.exists():
                import importlib,follow
                marker.unlink()
                import shopvision
                importlib.reload(shopvision)
                self.__class__=importlib.reload(follow).Follow
                self.block=None;self.draw()
                self.r.after(100,self.poll);return
            history=self.history.read()
            tail=self.lines()[self.n:]
            reloads=[j for j,l in enumerate(tail) if 'Continuing Standard run' in l]
            if reloads:
                if any(START.search(l) for l in tail):raise ValueError('已开始另一局')
                self.reload_room(self.n+reloads[-1]+1)
            stamp=getattr(self.history,'stamp',None)
            if self.block and stamp!=getattr(self,'stamp',None):self.block=None
            self.stamp=stamp
            export=D/'export-check'
            if export.exists():
                export.unlink()
                self.c.env._proc.send({'op':'save'})
                (D/'mirror-check.json').write_bytes(self.c.env._proc.recv())
            if not self.done and self.block and self.event[0]=='play' and len(self.ids)>1:
                from shopvision import read,capture
                pending=[e[0] for l in self.lines()[self.n+1:] if (e:=parse(l))]
                if self.check!=(self.n,bool(pending)):
                    self.check=(self.n,bool(pending));self.result=outcomes(self.c,self.ids,bool(pending) and set(pending)=={'end'});self.job=None;self.hit=None
                if self.job is None:self.job=self.vision.pool.submit(lambda:read(capture(),True))
                elif self.job.done():
                    try:i=distinguish(self.result,self.job.result())
                    except Exception:i=None
                    self.job=None
                    if i is not None and self.hit==i and set(pending)<={'end'}:
                        self.n+=1;self.block=None;self.step(i,'logged play + visible enemy hp')
                    self.hit=i
            if not self.done:
                f=self.f;floor=f['state']['g'][1];labels=f['labels']
                removal=next((i for i,s in enumerate(labels) if s.startswith('买 删牌')),None)
                event=labels and all('.pages.' in s for s in labels)
                self.buttons.active=bool(event)
                if f['state']['d']==4:
                    packs=[[zh(k) for k in s.removeprefix('卡包 ').split('+')] for s in labels]
                    i=self.buttons.poll((self.generation,'packs'),[],labels,events,packs=packs)
                    if i is not None and not any(sync.chosen(l) is not None for l in self.lines()[self.n:]):
                        self.block=None;self.step(i,'bundle screen')
                if f['state']['d']==10 and self.gridcal:
                    i=self.buttons.grid((self.generation,'grid'),labels,self.gridcal)
                    if i is not None:self.block=None;self.step(i,'calibrated grid click')
                if labels==['HEAL','SMITH'] or removal is not None or event:
                    if labels==['HEAL','SMITH']:i=self.eventvision.poll((floor,tuple(labels)),labels,events,f['state']['g'][2:4])
                    else:
                        titles=[]
                        for j,k in enumerate(labels):
                            template=events.get(k+'.title',title(f,j))
                            titles.append(title(f,j) if '{Potion}' in template or '{Relic}' in template else template)
                        i=self.buttons.poll((self.generation,floor,tuple(labels)),titles,labels,events,removal,f['state']['g'][2:4])
                    if i is not None:
                        self.block=None;self.step(i,'event result screen')
            for floor,buys in list(self.visual.items()):
                if floor not in history:continue
                stats=history[floor]['player_stats'][0]
                from collections import Counter
                evidence=Counter(x['id'].split('.')[-1] for x in stats.get('cards_gained',[]))
                for field in ['relic_choices','potion_choices']:
                    evidence.update(str(x.get('choice','')).split('.')[-1] for x in stats.get(field,[]) if x.get('was_picked'))
                if Counter(x.split()[1] for x in buys)-evidence or sum(price(x) for x in buys)>stats['gold_spent']:
                    raise ValueError('商店画面与结算记录未能核实，请核对助手记录')
                del self.visual[floor]
            if not self.done and not self.block:
                f=self.f;floor=f['state']['g'][1]
                if floor not in history and any(price(s) for s in f['labels']):
                    gold=f['state']['g'][4]
                    i=self.vision.poll((floor,gold,tuple(f['labels'])),gold,f['labels'])

                    if i is not None:self.step(i,'shop vision')
            if not self.done and self.block and infer(self.f,history,self.used[self.f['state']['g'][1]]) is not None:self.block=None
            if not self.block and not self.done:
                lines=self.lines()
                if len(lines)<self.n:raise ValueError('日志已重置')
                while not self.done:
                    labels=self.f['labels']
                    confirmed=D/(seed+'-confirmed.txt')
                    if confirmed.exists():
                        k=confirmed.read_text(encoding='utf8').strip()
                        if labels.count(k)==1:
                            self.step(labels.index(k),'player confirmed in chat');confirmed.unlink();continue
                    inferred=infer(self.f,history,self.used[self.f['state']['g'][1]])
                    floor=self.f['state']['g'][1];expected=self.history.settled(floor)
                    if inferred is None and expected and labels and all(x.startswith('THE_FUTURE_OF_POTIONS.') for x in labels) and len(set(labels))<len(labels):
                        inferred=sync.by_inventory(self.c,range(len(labels)),expected,'potions')
                    if inferred is not None:
                        self.step(inferred,'confirmed room history');continue
                    if labels==['离开']:
                        self.step(0,'sole exit');continue
                    if self.n>=len(lines):break
                    line=lines[self.n];event=parse(line)
                    if not event:self.n+=1;continue
                    kind,key=event
                    if kind in ('group','choose') and self.f['state']['d']==6:
                        parent=sync.parent_for_selection(self.c,sync.chosen(line))
                        if parent is not None:
                            self.step(parent,'unique event parent for logged selection');continue
                    if kind in ('group','choose') and self.used[floor] and self.used[floor][-1].startswith('卡包 ') and not any(x.startswith(('卡包 ','选 ')) for x in labels):
                        if sync.bundle([self.used[floor][-1]],sync.chosen(line))==0:
                            self.n+=1;self.step(None,'verified bundle receipt');continue
                    if kind in ('group','choose') and (any(x.startswith(('选 ','卡包 ')) for x in labels) or '确认' in labels):
                        cards=sync.chosen(line)[self.partial[self.n]:]
                        path=sync.selection_path(self.c,cards,expected)
                        if path:
                            self.group(path,line);continue
                        self.block='待核对选牌副本 '+line;self.event=('selection',cards) if cards and any(x=='选 '+cards[0] for x in labels) else ('manual',key);self.ids=[];self.draw();break
                    if kind=='group' and key:
                        self.block='等待事件分支 '+line;self.event=event;self.ids=[];self.draw();break
                    if kind=='group':kind,key='manual',line
                    used=self.used[self.f['state']['g'][1]]
                    if kind=='choose' and used and used[-1]=='出 CLEANSE' and not any(s.startswith('选 ') for s in labels) and any(vocab[x[0]]=='CARD.'+key[2:] for x in self.f['state'].get('exh',[])):
                        self.n+=1;self.step(None,'verified exhaust '+line);continue
                    if kind in ('won','get','reward','special','map') and self.f['state']['g'][8] and '结束回合' in labels:
                        idx=labels.index('结束回合')
                        self.c.env.snapshot(8)
                        try:
                            self.c.step(idx)
                            ended=self.c.o.done or not self.c.frame()['state']['g'][8]
                        finally:
                            self.c.o=self.c.env.restore(8);self.c.env.drop(8)
                        if ended:self.step(idx,'terminal turn confirmed by '+line);continue
                    if kind=='won' and not self.f['state']['g'][8]:
                        self.n+=1;continue
                    if 'chose cards []' in line and '取消' in labels:
                        self.n+=1;self.step(labels.index('取消'),line);continue
                    removal=[i for i,s in enumerate(labels) if s.startswith('买 删牌')]
                    if removal and 'chose cards []' in line:
                        self.n+=1;continue
                    if kind=='choose' and len(removal)==1:
                        self.step(removal[0],'shop removal selection');continue
                    if kind=='map' and 'Skip' in labels and any(s.startswith('拿 ') for s in labels):
                        self.step(labels.index('Skip'),'map after declined reward');continue
                    if kind=='choose' and labels==['HEAL','SMITH']:
                        self.step(1,'campfire card selection');continue
                    if kind=='get' and 'obtained RELIC.' in line and any(vocab[r[0]]=='RELIC.'+key for r in self.f['state'].get('rel',[])):
                        self.n+=1;self.step(None,'already owned '+key);continue
                    if kind=='reward' and any(s.startswith('拿 ') for s in labels):
                        self.n+=1;continue
                    if kind=='stop':raise ValueError(key)
                    if kind=='end' and self.enemy:self.n+=1;continue
                    if kind=='play':
                        ids=match(self.f,key)
                        if not ids and key[3]:
                            for j,s in enumerate(labels):
                                left,sep,right=s.partition(' → ')
                                if sep and left=='出 '+key[1]:
                                    template=zh(right)
                                    pattern=r'\d+'.join(re.escape(x) for x in re.split(r'\{\w+\}',template))
                                    if re.fullmatch(pattern,key[2]):ids.append(j)
                        if not ids and key[2]=='幼虫':
                            ids=[i for i,x in enumerate(labels) if x=='出 '+key[1]+' → TOUGH_EGG']
                        if not ids and key[3] and key[2]=='残杀千足虫':
                            ids=[i for i,x in enumerate(labels) if x.startswith('出 '+key[1]+' → DECIMILLIPEDE_SEGMENT_')]
                        if key[3]:ids=[i for i in ids if self.f["targets"][i]==key[3]]
                        classes=equivalence_classes(self.c.o)
                        seen=set();unique=[]
                        for i in ids:
                            k=(classes[i],str(self.f['state']['c'][i][2]))
                            if k not in seen:unique.append(i);seen.add(k)
                        ids=unique
                        if len(ids)>1 and self.f['best'] in ids and len({self.f['targets'][i] for i in ids})==1:
                            # Player opted to follow recommendations. Only the copy
                            # is provisional, the card ID and target are observed.
                            self.n+=1;self.step(self.f['best'],'provisional recommended copy '+line);continue
                    elif kind=='potion':
                        ids=[i for i,x in enumerate(labels) if x.split(' → ')[0]==key]
                        target=re.search(r'index (\d+)',line)
                        if target:ids=[i for i in ids if self.f['targets'][i]==target[1]]
                    elif kind=='choose':ids=[]
                    elif kind=='map' and '离开' in labels and (not any(x.startswith('买 ') for x in labels) or labels[self.f['best']]=='离开'):
                        self.step(labels.index('离开'),'exit on map');continue
                    else:ids=[i for i,x in enumerate(labels) if key in x]
                    if len(ids)!=1:
                        self.block='待补录 '+line[:100];self.event=event;self.ids=ids;self.draw();break
                    self.n+=1;self.step(ids[0],line)
        except Exception as e:self.fail(e)
        if not self.done:self.r.after(200,self.poll)
if __name__=='__main__':
    if '--from-start' in sys.argv:
        matches=list(START.finditer(LOG.read_text(encoding='utf8',errors='replace'))) if LOG.is_file() else []
        if not matches:raise SystemExit('当前日志没有单人开局记录，无法核对角色和种子。')
        m=matches[-1]
        seed=m[3];journal=D/(seed+'-start.jsonl')
        def restore():return Coach(seed,int(m[2]),m[1],'room-engine')
    c=restore()
    try:
        root=tk.Tk();app=Follow(root,c);root.mainloop()
    finally:c.env.close()













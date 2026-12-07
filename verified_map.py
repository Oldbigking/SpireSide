"""Locate a reachable visible map node from the current marker and map layout."""
import json,os,re
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
import gameio as ui
from follow import LOG, START

def active_save():
    role,asc,seed=list(START.finditer(LOG.read_text(encoding='utf8',errors='replace')))[-1].groups()
    for path in (Path(os.environ['APPDATA'])/'SlayTheSpire2/steam').glob('*/profile*/saves/current_run.save'):
        try:data=json.loads(path.read_bytes())
        except (OSError,ValueError):continue
        if data['rng']['seed']==seed and data['ascension']==int(asc) and data['players'][0]['character_id']=='CHARACTER.'+role:
            return data

def map_action(f,bs):
    if not any(t=='图例' for t,x,y in bs):return
    m=re.match(r'→ \((\d+),(\d+)\) (\w+)',f['labels'][f['best']])
    if not m:return
    col,row=int(m[1]),int(m[2])
    data=active_save()
    if data and row==0 and m[3]=='Ancient' and sum(label.startswith('→ ') for label in f['labels'])==1:
        old=data['visited_map_coords']
        if old and old[-1]['row']<15:return
        im=np.asarray(ui.shot());roi=im[271:359,324:478]
        ink=(roi.max(axis=2)<164).astype('uint8')
        ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        icons=[(324+x+w//2,271+y+h//2) for x,y,w,h,a in cv2.connectedComponentsWithStats(ink)[2][1:] if 43<w<125 and 39<h<87 and a>490]
        if len(icons)==1:return icons[0],dict(type='map',col=col,row=row)
        return
    if not data or not data['visited_map_coords']:return
    cur=data['visited_map_coords'][-1]
    layout=data['acts'][data['current_act_index']]['saved_map']
    nodes={(n['coord']['col'],n['coord']['row']):n for n in layout['points']}
    start=layout.get('start',{})
    if start.get('coord'):
        nodes[start['coord']['col'],start['coord']['row']]=start
    boss=layout.get('boss',{})
    if boss.get('coord'):
        nodes[boss['coord']['col'],boss['coord']['row']]=boss
    node=nodes.get((col,row));previous=nodes.get((cur['col'],cur['row']))
    if not node or not previous or row!=cur['row']+1:return
    if dict(col=col,row=row) not in previous['children']:return
    if node['type'].replace('_','').lower()!=m[3].replace('_','').lower():return
    im=np.asarray(ui.shot())
    if cur['row']==0 and row==1:
        px=202+61*col
        ink=(im[202:257,px-27:px+28].min(axis=2)<109).astype('uint8')
        ink=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        options=[(px-27+x+w//2,202+y+h//2) for x,y,w,h,a in cv2.connectedComponentsWithStats(ink)[2][1:] if 9<=w<=40 and 9<=h<=43 and a>=52]
        if len(options)==1:return options[0],dict(type='map',col=col,row=row)
        return
    circles=cv2.HoughCircles(cv2.cvtColor(im[:,150:635],cv2.COLOR_RGB2GRAY),cv2.HOUGH_GRADIENT,1,22,param1=70,param2=18,minRadius=14,maxRadius=24)
    if circles is None:return
    angles=np.linspace(0,2*np.pi,80,endpoint=False)
    def has_ink_ring(x,y,r):
        radii=np.arange(max(14,r-6),min(25,r+6))[:,None]
        ys=(y+np.sin(angles)*radii).astype(int)
        xs=(x+np.cos(angles)*radii).astype(int)
        if ys.min()<0 or ys.max()>=im.shape[0] or xs.min()<0 or xs.max()>=im.shape[1]:return False
        ring=im[ys,xs]
        return (ring.min(axis=(0,2))<125).mean()>.83
    marked=sorted((y,x+150) for x,y,r in circles[0] if 55<y<426 and abs(x+150-(202+61*cur['col']))<27 and has_ink_ring(x+150,y,r))
    if not marked:return
    cy,cx=marked[0]
    if node['type']=='boss' and previous['children']==[node['coord']]:
        top=im[100:260,274:530]
        dark=(top.min(axis=2)<113).astype('uint8')
        dark=cv2.morphologyEx(dark,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
        icons=[(274+x+w//2,100+y+h//2) for x,y,w,h,area in cv2.connectedComponentsWithStats(dark)[2][1:] if 63<w<177 and 46<h<159 and area>1150]
        if not icons:
            dark=cv2.morphologyEx((top.min(axis=2)<130).astype('uint8'),cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))
            icons=[(274+x+w//2,100+y+h//2) for x,y,w,h,area in cv2.connectedComponentsWithStats(dark)[2][1:] if 63<w<177 and 46<h<159 and area>1150]
        if len(icons)==1:return icons[0],dict(type='map',col=col,row=row)
        return
    px=202+61*col;py=int(cy-65)
    if not 65<py<390:return
    roi=im[py-23:py+24,px-28:px+29]
    # Ignore faded routes. Active nodes have a compact inked symbol.
    mask=(roi.min(axis=2)<113).astype('uint8')
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    candidates=[(x+w//2+px-28,y+h//2+py-23) for x,y,w,h,count in cv2.connectedComponentsWithStats(mask)[2][1:] if 9<=w<=43 and 9<=h<=42 and count>=52]
    if len(candidates)==1:return candidates[0],dict(type='map',col=col,row=row)

def confirmed_player(col,row):
    data=active_save()
    if not data or data['visited_map_coords'][-1]!={'col':col,'row':row}:return
    player=data['players'][0]
    keys=('character_id','current_hp','max_hp','gold','deck','potions','relics','max_potion_slot_count','max_energy','base_orb_slot_count')
    return {key:player[key] for key in keys if key in player}

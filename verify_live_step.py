"""Verify the paused Necrobinder decision using visible data and the client play log."""
import json
import time
import re
from pathlib import Path
import torch
from follow import Coach, title, summary, LOG, START, zh
from coach import engine
import gameio as ui
from shopvision import capture,read

d=ui.D
role,asc,seed=list(START.finditer(LOG.read_text(encoding='utf8',errors='replace')))[-1].groups()
assert (role,asc,seed)==('NECROBINDER','7','K2JUVTJ8GJU5')
p=d/(role+'-'+seed+'.jsonl')
c=Coach(seed,int(asc),role,'room-engine')
try:
    for row in map(json.loads,p.read_text(encoding='utf8').splitlines()):
        assert c.o.labels[row['i']]==row['raw']
        if 'room_player' in row:
            c.env._proc.send(dict(op='room_player',player=row['room_player']));c.env._proc.recv()
        c.step(row['i'])
    f=c.frame();i=f['best'];s=summary(f['state'])
    assert '生命 45' in s and '能量 3' in s and '格挡 0' in s
    assert s.splitlines()[1]=='打击、护卫、荒疫打击+、打击、防御'
    print('opponents',[(e['s'],e.get('hp'),e.get('id')) for e in f['state']['en'] if e['al']]);assert len([e for e in f['state']['en'] if e['al']])==3
    wanted=title(f,i);assert wanted=='出 防御'
    ui.u.SetForegroundWindow(ui.window());time.sleep(.25);assert ui.u.GetForegroundWindow()==ui.window().value,'foreground unavailable';ui.send(395,165,516,2);ui.send(395,165,517);ui.send(80,120);time.sleep(.3)
    scene=capture()
    scene.save(d/'verified-before.png')
    w,h=scene.size
    hud=[t for t,a,b in read(scene.crop((0,.65*h,.98*w,.88*h)), 'boxes')]
    assert all(t in hud for t in ['45/66','3/3','10/10','35/35'])
    third=[t for t,a,b in read(scene.crop((.81*w,.66*h,.9*w,.75*h)),'boxes')]
    assert '11/11' in third,third
    expected=s.splitlines()[1].split('、')
    proof=[]
    for slot,(x,want) in enumerate(zip([256,328,400,472,544],expected)):
        ui.send(x,422);time.sleep(.32)
        shot=capture()
        texts=[t for t,a,b in read(shot.crop((.18*w,.56*h,.82*w,.92*h)),'boxes') if b<.7]
        assert want in texts,(slot,want,texts)
        proof.append([slot+1,want])
    offset=LOG.stat().st_size
    hwnd=ui.window()
    ui.u.SetForegroundWindow(hwnd)
    time.sleep(.2)
    assert ui.u.GetForegroundWindow()==hwnd.value
    def move(x,y):
        assert ui.u.GetForegroundWindow()==hwnd.value
        pt=ui.w.POINT(*ui.point(hwnd,x,y))
        ui.u.ClientToScreen(hwnd,ui.c.byref(pt));ui.u.SetCursorPos(pt.x,pt.y)
    move(544,422);time.sleep(.2)
    ui.u.mouse_event(2,0,0,0,0)
    try:
        for j in range(1,13):
            move(544+(390-544)*j/12,422+(180-422)*j/12);time.sleep(.045)
    finally:ui.u.mouse_event(4,0,0,0,0)
    time.sleep(1.2)
    with LOG.open('rb') as stream:stream.seek(offset);tail=stream.read().decode('utf8','replace')
    played=re.findall(r'Player 1 playing card (\w+) \(no target\)',tail)
    assert played==['DEFEND_NECROBINDER'],tail
    row=dict(i=i,raw=c.o.labels[i],actual=wanted,suggest=wanted,floor=f['state']['g'][1],time=time.time(),source='Player 1 playing card DEFEND_NECROBINDER (no target)')
    with p.open('a',encoding='utf8') as out:print(json.dumps(row,ensure_ascii=False),file=out)
    c.step(i)
    ui.u.SetForegroundWindow(ui.window());time.sleep(.25);assert ui.u.GetForegroundWindow()==ui.window().value,'foreground unavailable';ui.send(395,165,516,2);ui.send(395,165,517);ui.send(80,120);time.sleep(.3)
    after=capture();after.save(d/'verified-after.png')
    check=[t for t,a,b in read(after.crop((0,.64*h,.31*w,.9*h)),'boxes')]
    result=dict(seed=seed,model_before=s,expected_hand=proof,client_hud=hud,third_enemy=third,model_choice=wanted,client_play=played,model_after=summary(c.frame()['state']),client_after_hud=check)
    (d/'verified-step.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(result)
finally:c.env.close()

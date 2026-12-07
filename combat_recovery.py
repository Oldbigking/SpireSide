"""Read visible combat controls to finish a fight after a confirmed state mismatch."""
import re
import time

def play_visible(ui, boxes, waitlog, read, pos):
    ui.send(100,100)
    time.sleep(.2)
    bs=boxes()
    def button(pattern):
        return next(((x,y) for t,x,y in bs if re.search(pattern,t)),None)
    if button("搜刮|^前进$|已暂停"):return False
    prompt=button("选择至多|选择最多|选.*张.*手牌|选择一张牌|选择要")
    if prompt:
        cards=[(x,y) for t,x,y in bs if t in ("攻击","技能","能力") and 120<y<340]
        if cards:
            ui.click(*cards[0]);time.sleep(.45)
            if not waitlog(pos,"chose cards",.5):ui.click(746,327)
            return bool(waitlog(pos,"chose cards",1))
    end=button("结束第")
    if not end:return False
    scene=ui.shot()
    enemies=[]
    for t,x,y in read(scene.crop((290,195,800,355)).resize((1020,320)),"boxes"):
        if re.fullmatch(r"\d+/\d+",t):enemies.append((int(t.split("/")[0]),290+510*x,195+160*y-26))
    if not enemies:return False
    hp,ex,ey=min(enemies)
    # Fan titles and type labels give the actual card centers.
    cards=[]
    for t,a,b in read(scene.crop((50,341,750,449)).resize((1400,216)),"boxes"):
        if t in ("攻击","技能","能力"):
            cards.append((t,50+700*a))
    for kind,x in sorted(cards,key=lambda item: {"攻击":0,"能力":1,"技能":2}[item[0]]):
        ui.drag(x,424,ex,ey)
        if waitlog(pos,"Player 1 playing card",.8):return True
        ui.send(100,100,516,2);ui.send(100,100,517)
    ui.click(*end)
    return bool(waitlog(pos,"performing move|won against|has died",3.5))

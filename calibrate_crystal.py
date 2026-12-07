"""Calibrate from an existing full-window screenshot. Does not capture the screen."""
import argparse,json,tkinter as tk
from settings import DATA_ROOT
from pathlib import Path
from PIL import Image,ImageTk
from event_sync import validate_grid
def main():
    p=argparse.ArgumentParser()
    p.add_argument('image',type=Path)
    p.add_argument('columns',type=int)
    p.add_argument('rows',type=int)
    args=p.parse_args()
    im=Image.open(args.image);im.thumbnail((1000,650))
    r=tk.Tk();r.title('水晶球校准 · 已有截图')
    photo=ImageTk.PhotoImage(im)
    steps=['棋盘左上角','棋盘右下角','小幅占卜左上角','小幅占卜右下角','大幅占卜左上角','大幅占卜右下角']
    prompt=tk.Label(r,text=steps[0]);prompt.pack()
    screen=tk.Label(r,image=photo,bd=0);screen.pack()
    pts=[]
    def click(e):
        pts.extend([e.x/im.width,e.y/im.height])
        if len(pts)<12:prompt.config(text=steps[len(pts)//2]);return
        cal=dict(size=[args.columns,args.rows],board=pts[:4],tools={'小':pts[4:8],'大':pts[8:]})
        try:validate_grid(cal)
        except ValueError:
            pts.clear();prompt.config(text='区域无效，请重新选择棋盘左上角');return
        (DATA_ROOT / 'crystal-grid.json').write_text(json.dumps(cal),encoding='utf8')
        r.destroy()
    screen.bind('<Button-1>',click);r.mainloop()
if __name__=='__main__':main()

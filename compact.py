import tkinter as tk
import re
BG='#20212b'
FG='#faf4e6'
GOLD='#f1c782'
MUTED='#c6c2d0'
FACE='Microsoft YaHei UI'

class Panel:
    def __init__(self,r):
        self.r=r
        r.configure(bg=BG);r.resizable(False,False)
        self.frame=tk.Frame(r,bg=BG,width=310,height=132)
        self.frame.pack();self.frame.pack_propagate(False)
        def field(y,size,color,bold=False):
            w=tk.Label(self.frame,anchor='w',justify='left',bg=BG,fg=color,font=(FACE,size,'bold' if bold else 'normal'))
            w.place(x=16,y=y)
            return w
        self.header=field(10,11,GOLD,True)
        self.action=field(40,20,FG,True)
        self.target=field(88,14,GOLD)
        self.more=field(125,13,MUTED)
        self.button=tk.Menubutton(self.frame,bg='#333442',fg=FG,activebackground='#494756',activeforeground=FG,font=(FACE,11),padx=8,cursor='hand2')
        self.button.place(x=294,y=8,anchor='ne')
        self.menu=tk.Menu(self.button,tearoff=0,font=(FACE,11),postcommand=self.populate)
        self.button.config(menu=self.menu)
        self.height=132
        self.signature=None
    def populate(self):
        m=self.menu;m.delete(0,'end')
        m.add_command(label='补录实际动作',state='disabled');m.add_separator()
        generation=self.generation
        def select(i):
            if generation==self.generation:self.manual(i)
        for i,x in enumerate(self.choices):m.add_command(label=x,command=lambda i=i:select(i))
        if self.blocked:m.add_separator();m.add_command(label='已处理，略过日志',command=lambda:select(None))
    def update(self,best,steps,blocked,choices,manual):
        self.blocked=blocked;self.choices=choices;self.manual=manual
        self.generation=getattr(self,'generation',0)+1
        sig=(best,tuple(steps),bool(blocked))
        if sig==self.signature:return
        self.signature=sig
        action,_,target=best.partition(' → ')
        self.header.config(text='待核对' if blocked else ('整组建议' if len(steps)>1 else '下一步'),fg='#ffa598' if blocked else GOLD)
        self.button.config(text='补录 ▾' if blocked else '•••')
        self.action.config(text='正在核对操作' if blocked else action.removeprefix('出 '),font=(FACE,16 if len(action)>10 else 20,'bold'))
        self.target.config(text='→ '+re.sub(r'（敌(\d+)，(\d+)血）',r'  ·  \1号',target) if target and not blocked else '')
        self.more.config(text='\n'.join(f'{j}.  {s}' for j,s in enumerate(steps[1:],2)))
        height=132+max(0,len(steps)-1)*28
        if height!=self.height:self.frame.config(height=height);self.height=height

def card(root,*args):
    if not hasattr(root,'panel'):root.panel=Panel(root)
    root.panel.update(*args)

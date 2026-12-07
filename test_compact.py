from compact import *
r=tk.Tk();r.withdraw()
def update(i):card(r,('结束回合','出 打击+ → 小啃兽（敌2，20血）')[i%2],[],None,[],print);r.update_idletasks()
def ids():return [r.winfo_id(),r.winfo_reqwidth(),r.winfo_reqheight(),*[x.winfo_id() for x in r.panel.frame.winfo_children()]]
update(0);before=ids()
for i in range(500):
    update(i)
    assert ids()==before
r.destroy();print('passed 500')

"""Supervise the local pilot. Start the next character only after a matching client run record."""
import json,os,subprocess,sys,time
from settings import DATA_ROOT
from pathlib import Path
from collections import Counter
D=DATA_ROOT / 'five'
root=Path(__file__).resolve().parent
history=Path(os.environ["APPDATA"])/"SlayTheSpire2"
roles=["REGENT","DEFECT","FOOL"]
def write(name,s):
    tmp=D/(name+".new");tmp.write_text(s,encoding="utf8");tmp.replace(D/name)
def state():
    try:return json.loads((D/"status.json").read_bytes())
    except (ValueError,OSError):return {}
def outcome(seed):
    for p in sorted(history.rglob("*.run"),key=lambda p:p.stat().st_mtime,reverse=True)[:6]:
        try:r=json.loads(p.read_bytes())
        except (ValueError,OSError):continue
        if r.get("seed")==seed and not r.get("was_abandoned"):return p
def main():
    role="REGENT";seed="Z71698PKZP62";tries=Counter()
    while not (D/"STOP").exists():
        time.sleep(4);s=state()
        if s.get("role")==role:seed=s["seed"]
        if seed and (res:=outcome(seed)):
            with (D/"watch.log").open("a",encoding="utf8") as fp:print(role,seed,res,file=fp)
            write("cmd","quit");time.sleep(2)
            if role==roles[-1]:write("watch-state","complete");return
            role=roles[roles.index(role)+1];seed=None
            p=subprocess.run([sys.executable,"-X","utf8","next_role.py",role],cwd=root)
            if p.returncode:write("watch-state","menu intervention "+role);return
            (D/"cmd").unlink(missing_ok=True)
            with (D/"out").open("w") as out,(D/"err").open("w") as err:
                subprocess.Popen([sys.executable,"-X","utf8","pilot.py"],cwd=root,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
            tries.clear();continue
        if s.get("role")!=role:continue
        key=(role,s["floor"],s["suggest"])
        if s.get("reason")=="waiting" and tries[key]<2 and not (D/"cmd").exists():
            tries[key]+=1;write("cmd","go")
        write("watch-state",str(key)+" "+s.get("reason",""))
if __name__=="__main__":main()

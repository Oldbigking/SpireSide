"""Run the six-character live test, using only client histories to count wins."""
from settings import DATA_ROOT
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import re

ROOT = Path(__file__).resolve().parent
DATA = DATA_ROOT / 'five'
HISTORY = Path(os.environ["APPDATA"])/"SlayTheSpire2/steam"
ASC = {"FOOL":7, "NECROBINDER":7, "IRONCLAD":9, "DEFECT":9, "REGENT":10, "SILENT":10}
LEDGER = DATA/"campaign.json"
LOG = HISTORY.parent/"logs/godot.log"
MAX_ATTEMPTS = 1 + 3

def next_character(attempts):
    for role in ASC:
        runs = [row for row in attempts if row["role"] == role]
        if len(runs) < MAX_ATTEMPTS and not any(row["won"] and not row["abandoned"] for row in runs):
            return role
    return None

def save(ledger):
    tmp = LEDGER.with_suffix(".tmp")
    tmp.write_text(json.dumps(ledger,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(LEDGER)

def command(cmd):
    p=DATA/"cmd.new"
    p.write_text(cmd,encoding="utf8")
    p.replace(DATA/"cmd")

def result(seed):
    files=sorted(HISTORY.glob("*/profile*/saves/history/*.run"), key=lambda f:f.stat().st_mtime, reverse=True)
    for f in files[:8]:
        data=json.loads(f.read_bytes())
        if data["seed"]==seed:return f,data

def main():
    ledger=json.loads(LEDGER.read_bytes()) if LEDGER.exists() else {"active":["FOOL","E7ML9VJ90DJN"],"attempts":[]}
    if ledger.get("complete") or not ledger.get("active"):
        return
    ledger["max_attempts_per_role"]=MAX_ATTEMPTS
    save(ledger)
    retries={}
    while not (DATA/"STOP").exists():
        role,seed=ledger["active"]
        finished=result(seed)
        if finished:
            path,data=finished
            if data["players"][0]["character"]!="CHARACTER."+role or data["ascension"]!=ASC[role]:
                raise RuntimeError("Client history identity mismatch")
            if not any(row["seed"]==seed for row in ledger["attempts"]):
                ledger["attempts"].append(dict(role=role,seed=seed,asc=ASC[role],won=data["win"],abandoned=data["was_abandoned"],floor=sum(map(len,data["map_point_history"])),history=str(path)))
            save(ledger)
            command("quit")
            time.sleep(3)
            role=next_character(ledger["attempts"])
            if role is None:
                ledger["active"]=None
                ledger["complete"]=True
                save(ledger)
                return
            launch=subprocess.run([sys.executable,"-X","utf8","next_role.py",role],capture_output=True,text=True,encoding="utf8",cwd=ROOT)
            if launch.returncode:raise RuntimeError(launch.stderr+launch.stdout)
            match=re.search(r"singleplayer (\w+) run\. Ascension: (\d+) Seed: (\w+)",launch.stdout)
            if not match or match[1]!=role or int(match[2])!=ASC[role]:raise RuntimeError("Launch mismatch")
            ledger["active"]=[role,match[3]]
            save(ledger)
            (DATA/"cmd").unlink(missing_ok=True)
            with (DATA/"out").open("w") as out,(DATA/"err").open("w") as err:
                subprocess.Popen([sys.executable,"-X","utf8","pilot.py"],cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
            retries.clear()
        else:
            try:status=json.loads((DATA/"status.json").read_bytes())
            except (ValueError,OSError):status={}
            key=(seed,status.get("floor"),status.get("suggest"))
            if status.get("seed")==seed and status["reason"]=="waiting" and retries.get(key,0)<2 and not (DATA/"cmd").exists():
                command("go")
                retries[key]=retries.get(key,0)+1
        time.sleep(4)

if __name__=="__main__":main()

from settings import DATA_ROOT
from pathlib import Path
import sys, json, os, hashlib
D=DATA_ROOT
V=D/"raw/game-v0.114.0"
sys.path.insert(0,str(V/"tools"))
from ability_test import load_net, MODE_RUN
import torch, numpy as np
import sts2env.env as engine
from sts2rl.greedy import merged_argmax
from sts2rl.features import Ragged,collate_ragged
from sts2rl.replay import describe
engine.DOTNET=D/"sdk/dotnet.exe"
torch.set_num_threads(2)
WEIGHTS=dict(NECROBINDER='weights-v6/necrobinder_raw_v25875.pt',IRONCLAD='weights-v6/ironclad_ema_v24782.pt',SILENT='weights-v4/silent_ema_v26428.pt',REGENT='weights-v2/regent_student_e8.pt',DEFECT='weights-v1/student_e_v165018.pt',FOOL='weights-v5/fool_ema_v24181.pt')
class Coach:
    def __init__(self,seed,asc,character='NECROBINDER',engine_dir='room-engine'):
        w=D/'weights'/WEIGHTS[character]
        manifest=json.loads((Path(__file__).resolve().parent/'install/weights.json').read_bytes())
        expected=next(x['sha256'] for x in manifest if x['tag']+'/'+x['name']==WEIGHTS[character])
        with w.open('rb') as model_file:
            actual=hashlib.file_digest(model_file,'sha256').hexdigest()
        if actual!=expected:
            raise ValueError("checkpoint checksum")
        self.net,blob=load_net(str(w))
        self.fmt=blob['obs_format']
        old=os.environ.copy()
        try:
            for k in ['APPDATA','LOCALAPPDATA','HOME','USERPROFILE']:
                p=D/'sandbox'/k
                p.mkdir(parents=True,exist_ok=True)
                os.environ[k]=str(p)
            self.env=engine.Sts2Env(dll=D/engine_dir/"Sts2Headless.dll",labels=True,log=sys.stderr)
        finally:
            for k in ('APPDATA','LOCALAPPDATA','HOME','USERPROFILE'):
                if k in old:os.environ[k]=old[k]
                else:os.environ.pop(k,None)
        self.env._proc.send(dict(op='reset',mode='run',character=character,ascension=asc,seed=seed,obs_format=self.fmt,snapshots=True,labels=True,route_summary=True))
        self.o=engine.parse(self.env._proc.recv())
    @torch.inference_mode()
    def frame(self):
        rg=Ragged.from_obs([self.o],np.array([MODE_RUN]))
        logits,_=self.net(collate_ragged(rg).to(torch.device("cpu")))
        p=logits[0,:self.o.num_actions].softmax(-1).numpy()
        a=merged_argmax(self.o,p)
        state=describe(self.o,a,p)
        return dict(best=int(a),targets=[str(x[2][3]) if x[2] and x[2][0]==2 else "" for x in state["c"]],labels=self.o.labels,state=state)
    def step(self,i):
        self.o=self.env.step(i)
if __name__=='__main__':
    c=Coach(sys.argv[1],int(sys.argv[2]))
    try:
        for i in sys.argv[3:]:
            c.step(int(i))
        combat=False
        for _ in range(150):
            f=c.frame()
            print(json.dumps(f,ensure_ascii=False),flush=True)
            if not os.getenv('SMOKE') or (combat and not f['state']['g'][8]): break
            combat |= bool(f['state']['g'][8])
            c.step(f['best'])
    finally: c.env.close()








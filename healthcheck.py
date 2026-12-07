import tkinter
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from coach import Coach, WEIGHTS
import follow

def main():
    window = tkinter.Tk()
    window.withdraw()
    window.update_idletasks()
    window.destroy()
    for role in WEIGHTS:
        c = Coach("SPIRESIDE01", 0, role, "room-engine")
        try:
            f = c.frame()
            if not 0 <= f["best"] < len(f["labels"]):
                raise RuntimeError(f"Invalid recommendation for {role}")
            if role=="DEFECT":
                with tempfile.TemporaryDirectory() as tmp:
                    folder=Path(tmp)
                    log=folder/"fixture.log"
                    log.write_text("Embarking on a singleplayer DEFECT run. Ascension: 0 Seed: SPIRESIDE01\n")
                    root=tkinter.Tk()
                    root.withdraw()
                    try:
                        with patch.multiple(follow,D=folder,LOG=log,seed="SPIRESIDE01",journal=folder/"fixture.jsonl"),patch.object(sys,"argv",["follow.py","--from-start"]):
                            panel=follow.Follow(root,c)
                            root.update_idletasks()
                            shown=json.loads((folder/"current.json").read_bytes())
                            assert not panel.done and shown["best"]==follow.title(f,f["best"])
                    finally:
                        root.destroy()
            print("OK", role, flush=True)
        finally:
            c.env.close()

if __name__ == "__main__":
    main()

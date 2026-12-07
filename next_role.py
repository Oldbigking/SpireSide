"""Start a standard single-player run from a verified menu on the live client."""
import os
import re
import sys
import time
from pathlib import Path

import torch  # Initialize native dependencies before Windows Graphics Capture.
import gameio
from shopvision import capture, read

PORTRAITS = {
    "IRONCLAD": (263, "铁甲战士"), "SILENT": (309, "静默猎手"),
    "REGENT": (354, "储君"), "NECROBINDER": (399, "亡灵契约师"),
    "DEFECT": (445, "故障机器人"), "FOOL": (490, "愚者"),
}
LOG = Path(os.environ["APPDATA"]) / "SlayTheSpire2/logs/godot.log"

def start(role):
    initial = LOG.stat().st_size
    x, title = PORTRAITS[role]
    standard = False
    clicked_start = False
    for _ in range(28):
        with LOG.open("rb") as stream:
            stream.seek(initial)
            events = stream.read().decode("utf8", "replace")
        if "Embarking on" in events:
            match = re.search(r"Embarking on a singleplayer (\w+) run\. Ascension: (\d+) Seed: (\w+)", events)
            if not match or match[1] != role or not standard:
                raise RuntimeError("Unexpected run identity")
            print(match[0], flush=True)
            return match.groups()
        if clicked_start:
            time.sleep(1)
            continue
        frame = read(capture(), "boxes")
        points = {t.strip(): (a*800,b*450) for t,a,b in frame}
        if "放弃当前游戏" in points:
            raise RuntimeError("Active game on menu")
        if "标准模式" in points and any("每日" in t for t in points):
            gameio.click(*points["标准模式"])
            standard = True
        elif standard and any(370 < b < 440 for a,b in points.values()) == False and not any(280 < b < 361 for a,b in points.values()):
            time.sleep(.6)
            continue
        elif standard:
            gameio.click(x,393)
            time.sleep(.8)
            with LOG.open("rb") as stream:
                stream.seek(initial)
                chosen = re.findall(rb"CHARACTER\.(\w+) ascension set to preferred: (\d+)",stream.read())
            titles=[t for t,a,b in read(capture(),"boxes") if .12<a<.39 and .28<b<.45]
            if title not in titles and (not chosen or chosen[-1][0].decode()!=role):
                raise RuntimeError(f"Unverified character {title}: {titles}")
            gameio.click(742,327)
            clicked_start=True
        else:
            label=next((s for s in ("单人模式","返回主菜单","回到主菜单","主菜单","继续","完成","返回标题") if s in points),None)
            if label:gameio.click(*points[label])
        time.sleep(1.2)
    raise RuntimeError("Menu transition timed out")

if __name__=="__main__":
    start(sys.argv[1])

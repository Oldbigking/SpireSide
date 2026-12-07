"""Install and check a private Windows runtime. Run via SpireSide.cmd."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import winreg
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from settings import DATA_ROOT as HOME

VERSION = "v0.114.0"
COMMIT = "51b6ccba61d181740a040be0d76874a8f72ad544"
SOURCE = HOME / "raw" / ("game-" + VERSION)
CACHE = HOME / "downloads"
SDK = HOME / "sdk" / "dotnet.exe"
MANIFEST = json.loads((ROOT / "install/weights.json").read_bytes())

def run(*args, cwd=ROOT):
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)

def digest(path, algorithm):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()

def download(url, target, checksum=None, algorithm="sha256", asset=False):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and (not checksum or digest(target, algorithm)==checksum):
        return
    part = target.with_suffix(target.suffix+".part")
    headers = ["-H", "Accept: application/octet-stream"] if asset else []
    run("curl.exe","--fail","--location","--silent","--show-error","--retry","3","--connect-timeout","25",*headers,"-o",part,url)
    if checksum and digest(part, algorithm)!=checksum:
        raise ValueError(f"Checksum mismatch: {target.name}")
    part.replace(target)

def game_folder():
    if os.getenv("SPIRESIDE_GAME"):
        candidates=[Path(os.environ["SPIRESIDE_GAME"])]
    else:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as key:
            steam=Path(winreg.QueryValueEx(key,"SteamPath")[0])
        libraries=[steam]
        cfg=steam/"steamapps/libraryfolders.vdf"
        if cfg.exists():
            libraries.extend(Path(x.replace("\\\\","\\")) for x in re.findall(r'"path"\s*"([^"]+)"',cfg.read_text("utf8")))
        candidates=[p/"steamapps/common/Slay the Spire 2" for p in libraries]
    for p in candidates:
        if (p/"release_info.json").is_file() and json.loads((p/"release_info.json").read_bytes()).get("version")==VERSION and (p/"SlayTheSpire2.pck").is_file():
            return p
    raise RuntimeError("需要已安装的杀戮尖塔 2 v0.114.0；可设置 SPIRESIDE_GAME 指向游戏目录。")

def source():
    marker=SOURCE/".spireside-patch"
    patch=ROOT/"install/engine.patch"
    stamp=COMMIT+digest(patch,"sha256")
    if marker.exists() and marker.read_text()==stamp:return
    if not shutil.which("git"):
        raise RuntimeError("Git for Windows is required. Install it and reopen SpireSide.cmd.")
    bare=CACHE/"upstream.git"
    run("git","init","--bare",bare)
    run("git","-C",bare,"fetch","--depth=1","https://github.com/hmty-CHEN/AlphaDefect-Public.git",COMMIT)
    archive=CACHE/"upstream.zip"
    run("git","-C",bare,"archive","-o",archive,COMMIT+":game-"+VERSION)
    SOURCE.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:z.extractall(SOURCE)
    run("git","apply","--whitespace=nowarn",patch,cwd=SOURCE)
    marker.write_text(stamp)

def sdk():
    if SDK.exists():return
    meta=CACHE/"dotnet9.json"
    download("https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/9.0/releases.json",meta)
    packages=json.loads(meta.read_bytes())["releases"][0]["sdk"]["files"]
    file=next(f for f in packages if f["rid"]=="win-x64" and f["url"].endswith(".zip"))
    archive=CACHE/"sdk.zip"
    download(file["url"],archive,file["hash"].lower(),"sha512")
    with zipfile.ZipFile(archive) as z:z.extractall(SDK.parent)

def model(asset):
    path=HOME/"weights"/asset["tag"]/asset["name"]
    print(f"核对权重文件 {asset['tag']}/{asset['name']}",flush=True)
    try:download(asset["url"],path,asset["sha256"])
    except (ValueError,subprocess.CalledProcessError):
        download(asset["api"]+"?spireside="+str(time.time_ns()),path,asset["sha256"],asset=True)
    return dict(file=str(path),expected="sha256:"+asset["sha256"])

def install(game):
    CACHE.mkdir(parents=True,exist_ok=True)
    run(sys.executable,"-m","pip","install","-r",ROOT/"install/requirements.txt")
    source()
    sdk()
    target=HOME/"game"
    target.mkdir(exist_ok=True)
    for p in (game/"data_sts2_windows_x86_64").glob("*.dll"):
        shutil.copy2(p,target/p.name)
    run(sys.executable,"-X","utf8",SOURCE/"tools/extract_pck.py",game/"SlayTheSpire2.pck",target/"res","localization/")
    run(SDK,"build",SOURCE/"engine/Sts2Headless/Sts2Headless.csproj","-c","Release","-p:Sts2GameDir="+str(target),"-o",HOME/"room-engine")
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(model,MANIFEST))
    tmp=HOME/"verification.tmp"
    tmp.write_text(json.dumps(rows),encoding="utf8")
    tmp.replace(HOME/"verification.json")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--repair",action="store_true")
    args=parser.parse_args()
    game=game_folder()
    ready=HOME/"ready-v1"
    stamp=hashlib.sha256(b"".join((ROOT/p).read_bytes() for p in ("install/setup.py","install/requirements.txt","install/weights.json","install/engine.patch"))).hexdigest()
    if args.repair or not ready.exists() or ready.read_text()!=stamp:
        import msvcrt
        with (HOME/"setup.lock").open("a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            ready.unlink(missing_ok=True)
            install(game)
            run(sys.executable,"-X","utf8",ROOT/"healthcheck.py")
            ready.write_text(stamp)
    elif args.check:
        run(sys.executable,"-X","utf8",ROOT/"healthcheck.py")
    if not args.check:
        run(sys.executable,"-X","utf8",ROOT/"follow.py","--from-start")

if __name__=="__main__":
    main()

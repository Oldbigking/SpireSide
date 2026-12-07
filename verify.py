"""Independently verify every file in the pinned upstream releases."""
import hashlib
import json
from pathlib import Path
from settings import DATA_ROOT

def main():
    assets = json.loads((Path(__file__).parent / "install/weights.json").read_bytes())
    good = 0
    for asset in assets:
        path = DATA_ROOT / "weights" / asset["tag"] / asset["name"]
        if path.is_file():
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() == asset["sha256"]:
                    good += 1
                    continue
        print("Missing or invalid:", path)
    print(f"{good}/{len(assets)} verified")
    return good != len(assets)

if __name__ == "__main__":
    raise SystemExit(main())

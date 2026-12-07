import os
from pathlib import Path

DATA_ROOT = Path(os.environ.get("SPIRESIDE_HOME") or Path(os.environ["LOCALAPPDATA"]) / "SpireSide").resolve()

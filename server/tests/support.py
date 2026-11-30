"""Isolated process data and imports for backend regression tests."""
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
scratch = ROOT / ".superpowers"
scratch.mkdir(exist_ok=True)
DATA = tempfile.TemporaryDirectory(prefix="backend-tests-", dir=scratch)
os.environ["DATA_DIR"] = DATA.name
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["NODE_EXE"] = str(ROOT / "server/runtime/node/node.exe")
os.environ["NODE_PATH"] = str(ROOT / "server/node_modules")
sys.path.insert(0, str(ROOT / "server"))

import duckai_backend as backend
import main as api

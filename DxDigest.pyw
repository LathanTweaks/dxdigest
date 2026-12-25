"""Double-click this file on Windows with Python and Tk installed."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    runpy.run_module("dxdigest.gui", run_name="__main__")

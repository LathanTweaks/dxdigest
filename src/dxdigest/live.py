"""Run DxDiag on this PC (Windows only) and read the report it saves.

DxDiag only reads system information. DxDigest starts it with ``/t`` so it
writes the text report to a temporary folder, which is deleted afterwards.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .dxdiag import DxDiagError, decode


def dxdiag_path() -> str:
    # Windows environment variable names are case-insensitive.
    return str(Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "dxdiag.exe")


def command(out_file: str) -> list[str]:
    return [dxdiag_path(), "/t", out_file]


def _wait_for(path: Path, deadline: float) -> None:
    """DxDiag can return before it finishes writing, so wait until the file stops growing."""
    last = -1
    while time.monotonic() < deadline:
        size = path.stat().st_size if path.exists() else -1
        if size > 0 and size == last:
            return
        last = size
        time.sleep(1.0)
    raise DxDiagError("DxDiag did not finish writing its report in time.")


def run(timeout: float = 180.0) -> str:
    """Return the text of a fresh DxDiag report from this PC."""
    if sys.platform != "win32":
        raise DxDiagError("Running DxDiag needs Windows. On other systems, pass a saved DxDiag.txt.")
    with tempfile.TemporaryDirectory(prefix="dxdigest-") as folder:
        out = Path(folder) / "DxDiag.txt"
        deadline = time.monotonic() + timeout
        try:
            subprocess.run(command(str(out)), check=False, timeout=timeout, capture_output=True)
        except FileNotFoundError as exc:
            raise DxDiagError(f"DxDiag was not found at {dxdiag_path()}.") from exc
        except subprocess.TimeoutExpired as exc:
            raise DxDiagError("DxDiag did not finish in time.") from exc
        _wait_for(out, deadline)
        return decode(out.read_bytes())

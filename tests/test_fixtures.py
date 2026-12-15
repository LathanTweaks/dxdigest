from __future__ import annotations

import importlib.util
from pathlib import Path

from helpers import FIXTURES


def test_fixtures_match_their_generator(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("generate", FIXTURES / "generate.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.write(tmp_path)
    for name in module.FILES:
        assert (tmp_path / name).read_bytes() == (FIXTURES / name).read_bytes(), name

from __future__ import annotations

import re
from pathlib import Path

from dxdigest.checks import CHECKS, analyze
from dxdigest.dxdiag import read
from dxdigest.livedumps import GRAPHICS, HARDWARE, MEANINGS, NAMES

ROOT = Path(__file__).parent.parent
FIXTURES = ROOT / "tests" / "fixtures"


def test_every_check_is_documented() -> None:
    text = (ROOT / "docs" / "checks.md").read_text(encoding="utf-8")
    assert re.findall(r"^## `([a-z-]+)`", text, flags=re.MULTILINE) == list(CHECKS)


def test_checks_only_use_documented_ids() -> None:
    for fixture in FIXTURES.glob("*.txt"):
        assert {f.check for f in analyze(read(fixture)).findings} <= set(CHECKS)


def test_grouped_and_explained_codes_have_names() -> None:
    assert set(MEANINGS) | GRAPHICS | HARDWARE <= set(NAMES)


def test_readme_example_matches_the_tool() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    block = readme.split("$ dxdigest --problems-only tests/fixtures/gaming-pc.txt\n", 1)[1].split("```", 1)[0]
    from dxdigest.checks import analyze as run
    from dxdigest.report import to_text

    assert block == to_text(run(read(FIXTURES / "gaming-pc.txt")), show_ok=False)

from __future__ import annotations

from pathlib import Path

from dxdigest.dxdiag import DxDiag, parse

FIXTURES = Path(__file__).parent / "fixtures"


def rule(title: str) -> str:
    return "-" * len(title)


def make(sections: dict[str, list[str]]) -> str:
    """Build a small report. System Information gets an Operating System line if none is given."""
    sections = dict(sections)
    info = sections.setdefault("System Information", [])
    if not any("Operating System:" in line for line in info):
        info.insert(0, "Operating System: Windows 11 Pro 64-bit (10.0, Build 26100)")
    out: list[str] = []
    for title, lines in sections.items():
        out += [rule(title), title, rule(title), *lines, ""]
    return "\n".join(out)


def report(sections: dict[str, list[str]]) -> DxDiag:
    return parse(make(sections))

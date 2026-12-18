"""Render a report as text, Markdown or JSON.

Nothing here prints the machine name or Machine Id: they are never read into
the summary, so a report is safe to post on a help forum.
"""

from __future__ import annotations

import json
from typing import Any

from . import __version__
from .checks import Report
from .dxdiag import Display, DxDiag

ICONS = {"fail": "FAIL", "warn": "WARN", "info": "INFO", "ok": "OK"}
HEADLINES = {
    "fail": "Problems found that need fixing",
    "warn": "Some things are worth a look",
    "ok": "No problems found",
}


def _gb(mb: int | None) -> str:
    if mb is None:
        return "unknown"
    if mb < 1024:
        return f"{mb} MB"
    return f"{mb // 1024} GB" if mb % 1024 == 0 else f"{mb / 1024:.1f} GB"


def _display_line(d: Display) -> str:
    parts = [d.name]
    if d.dedicated_mb:
        parts.append(f"{_gb(d.dedicated_mb)} dedicated memory")
    if d.driver_version:
        dated = f", dated {d.driver_date}" if d.driver_date else ""
        parts.append(f"driver {d.driver_version}{dated}")
    line = ", ".join(parts)
    if d.current:
        screen = d.monitor or "display"
        preferred = f" (preferred {d.native})" if d.native and d.native != d.current else ""
        line += f"; {screen}: {d.current}{preferred}"
    return line


def summary(r: DxDiag) -> list[tuple[str, str]]:
    """The facts a helper asks for first, without anything that identifies the PC."""
    s = r.system
    rows: list[tuple[str, str]] = [("Windows", s.get("Operating System", ""))]
    maker = " ".join(v for v in (s.get("System Manufacturer", ""), s.get("System Model", "")) if v)
    if maker and "system manufacturer" not in maker.lower():
        rows.append(("PC", maker))
    rows.append(("Processor", " ".join(s.get("Processor", "").split())))
    memory = _gb(r.megabytes("Memory"))
    usable = r.megabytes("Available OS Memory")
    rows.append(("Memory", f"{memory} ({_gb(usable)} usable)" if usable else memory))
    for i, d in enumerate(r.displays, 1):
        rows.append((f"Graphics {i}" if len(r.displays) > 1 else "Graphics", _display_line(d)))
    rows.append(("DirectX", s.get("DirectX Version", "")))
    for drive in r.drives:
        free, total = drive.free_gb, drive.total_gb
        if free is not None and total:
            value = f"{free:g} GB free of {total:g} GB"
        elif total:
            value = f"Free space unknown ({total:g} GB total)"
        elif free is not None:
            value = f"{free:g} GB free (total capacity unknown)"
        else:
            continue
        rows.append((f"Drive {drive.letter.rstrip(':')}", value))
    rows.append(("Report taken", s.get("Time of this report", "")))
    return [(k, v) for k, v in rows if v]


def to_dict(report: Report) -> dict[str, Any]:
    return {
        "tool": f"dxdigest {__version__}",
        "verdict": report.verdict,
        "summary": dict(summary(report.report)),
        "findings": [
            {"check": f.check, "status": f.status, "title": f.title, "detail": f.detail}
            for f in report.sorted()
        ],
    }


def to_json(report: Report) -> str:
    return json.dumps(to_dict(report), indent=2, ensure_ascii=False)


def to_text(report: Report, *, show_ok: bool = True) -> str:
    out = [f"DxDigest: {HEADLINES[report.verdict]}", ""]
    shown = [f for f in report.sorted() if show_ok or f.status != "ok"]
    for f in shown:
        out.append(f"[{ICONS[f.status]}] {f.title}")
        out.extend(f"       {line}" for line in f.detail.splitlines())
    if shown:
        out.append("")
    width = max(len(k) for k, _ in summary(report.report))
    out.extend(f"{k.rjust(width)}: {v}" for k, v in summary(report.report))
    return "\n".join(out) + "\n"


def _cell(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;")


def to_markdown(report: Report, *, show_ok: bool = True) -> str:
    out = [f"**DxDigest: {HEADLINES[report.verdict]}**", ""]
    for f in report.sorted():
        if f.status == "ok" and not show_ok:
            continue
        detail = f" {_cell('; '.join(f.detail.splitlines()))}" if f.detail else ""
        out.append(f"- **{ICONS[f.status]}** {_cell(f.title)}.{detail}")
    out += ["", "| | |", "|---|---|"]
    out.extend(f"| {_cell(k)} | {_cell(v)} |" for k, v in summary(report.report))
    out += [
        "",
        f"<sub>Made with dxdigest {__version__} from a DxDiag report. Machine name and ID left out.</sub>",
    ]
    return "\n".join(out) + "\n"

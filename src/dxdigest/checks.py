"""Turn a parsed DxDiag report into findings, most serious first."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from .dxdiag import DxDiag, parse_dates
from .livedumps import GRAPHICS, HARDWARE, lookup

ORDER = {"fail": 0, "warn": 1, "info": 2, "ok": 3}
CHECKS = (
    "display-driver",
    "dxdiag-notes",
    "problem-reports",
    "refresh-rate",
    "gpu-driver-age",
    "memory",
    "drive-space",
)


@dataclass(frozen=True)
class Limits:
    driver_age_days: int = 730
    refresh_tolerance_hz: float = 1.0
    usable_memory_ratio: float = 0.75
    commit_free_ratio: float = 0.10
    drive_free_ratio: float = 0.10
    small_drive_gb: float = 32.0
    system_drive_min_gb: float = 15.0
    data_drive_min_gb: float = 50.0


@dataclass(frozen=True)
class Finding:
    check: str
    status: str
    title: str
    detail: str = ""


@dataclass
class Report:
    report: DxDiag
    findings: list[Finding] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        statuses = {f.status for f in self.findings}
        for status in ("fail", "warn"):
            if status in statuses:
                return status
        return "ok"

    def sorted(self) -> list[Finding]:
        return sorted(self.findings, key=lambda f: ORDER[f.status])


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def check_notes(r: DxDiag) -> list[Finding]:
    problems = [(tab, text) for tab, text in r.notes if text.rstrip(".").lower() != "no problems found"]
    if not r.notes:
        return [Finding("dxdiag-notes", "info", "The report has no DxDiag Notes section")]
    if not problems:
        return [Finding("dxdiag-notes", "ok", "DxDiag's own checks found no problems")]
    return [
        Finding("dxdiag-notes", "warn", f"DxDiag reports a problem on {tab}", text) for tab, text in problems
    ]


def check_display_driver(r: DxDiag) -> list[Finding]:
    if not r.displays:
        return [Finding("display-driver", "warn", "The report lists no display device")]
    found: list[Finding] = []
    for d in r.displays:
        if d.basic_driver:
            found.append(
                Finding(
                    "display-driver",
                    "fail",
                    f"No graphics driver is installed ({d.name})",
                    "Windows is using its fallback display driver, so games and video acceleration "
                    "will not work properly. Install the driver from the graphics card or PC maker.",
                )
            )
        if d.has_problem_code:
            found.append(
                Finding(
                    "display-driver",
                    "fail",
                    f"Windows reports a problem with {d.name}: {d.problem_code}",
                    "Device Manager shows the same code with an explanation.",
                )
            )
    return found or [Finding("display-driver", "ok", "Every graphics device has a working driver")]


def check_refresh_rate(r: DxDiag, limits: Limits) -> list[Finding]:
    found: list[Finding] = []
    compared = 0
    for d in r.displays:
        if d.current is None or d.native is None:
            continue
        compared += 1
        who = d.monitor or f"The display on {d.name}"
        if d.current.hz < d.native.hz - limits.refresh_tolerance_hz:
            found.append(
                Finding(
                    "refresh-rate",
                    "warn",
                    f"{who} runs at {d.current.rate}, below its preferred {d.native.rate}",
                    "Windows display settings, under Advanced display, let you choose the refresh rate.",
                )
            )
        if (d.current.width, d.current.height) < (d.native.width, d.native.height):
            found.append(
                Finding(
                    "refresh-rate",
                    "info",
                    f"{who} runs at {d.current.width}x{d.current.height}, "
                    f"below its native {d.native.width}x{d.native.height}",
                    "This can be on purpose, but text and images look sharpest at the native resolution.",
                )
            )
    if found:
        return found
    if compared:
        return [Finding("refresh-rate", "ok", "Displays run at or above their preferred refresh rate")]
    return [Finding("refresh-rate", "info", "The report does not show the displays' preferred modes")]


def _age_days(report_dates: list[date], driver_dates: list[date]) -> int | None:
    """The smallest age the driver could have. Dates are read both ways when they are ambiguous."""
    if not report_dates or not driver_dates:
        return None
    return min((rep - drv).days for rep in report_dates for drv in driver_dates)


def check_driver_age(r: DxDiag, limits: Limits) -> list[Finding]:
    found: list[Finding] = []
    for d in r.displays:
        if d.basic_driver:
            continue
        age = _age_days(r.report_dates, parse_dates(d.driver_date))
        if age is None:
            continue
        if age >= limits.driver_age_days:
            years = age // 365
            found.append(
                Finding(
                    "gpu-driver-age",
                    "warn",
                    f"The {d.name} driver is over {_plural(years, 'year')} older than the report",
                    f"Driver {d.driver_version}, dated {d.driver_date}. Newer drivers often fix crashes "
                    "and performance problems in recent games.",
                )
            )
        else:
            found.append(Finding("gpu-driver-age", "ok", f"The {d.name} driver is recent"))
    return found


def check_memory(r: DxDiag, limits: Limits) -> list[Finding]:
    installed, usable = r.megabytes("Memory"), r.megabytes("Available OS Memory")
    found: list[Finding] = []
    os_name = r.system.get("Operating System", "")
    if installed and "32-bit" in os_name and installed > 4096:
        found.append(
            Finding(
                "memory",
                "warn",
                f"32-bit Windows can use only about 4 GB of the {installed // 1024} GB installed",
                "A 64-bit edition of Windows can use all of it.",
            )
        )
    elif installed and usable and usable < installed * limits.usable_memory_ratio:
        found.append(
            Finding(
                "memory",
                "warn",
                f"Windows can use {usable} MB of the {installed} MB installed",
                "Memory reserved for hardware such as built-in graphics explains a small gap. A large one "
                "can mean a memory stick is not seated or a setting limits memory.",
            )
        )
    page = r.page_file
    if page:
        used, available = page
        if available < (used + available) * limits.commit_free_ratio:
            found.append(
                Finding(
                    "memory",
                    "warn",
                    "Memory was nearly full when the report was taken",
                    f"{used} MB in use and {available} MB left, counting the page file. "
                    "Programs can slow down or close when it runs out.",
                )
            )
    if found:
        return found
    if installed:
        return [Finding("memory", "ok", f"Windows can use the memory installed ({installed // 1024} GB)")]
    return []


def check_drive_space(r: DxDiag, limits: Limits) -> list[Finding]:
    found: list[Finding] = []
    for drive in r.drives:
        is_system_drive = drive.letter.upper() == r.system_drive
        free, total = drive.free_gb, drive.total_gb
        where = f"{drive.letter} has {free:g} GB free" if free is not None else ""
        if total:
            where += f" of {total:g} GB"
        low = free is not None and total is not None and free < total * limits.drive_free_ratio
        if is_system_drive:
            if free is not None and (low or free < limits.system_drive_min_gb):
                found.append(
                    Finding(
                        "drive-space",
                        "warn",
                        f"The Windows drive is nearly full: {where}",
                        "Windows updates, the page file and game installs can fail when it runs out.",
                    )
                )
            elif free is None or not total:
                found.append(
                    Finding(
                        "drive-space",
                        "info",
                        f"Could not fully assess free space on the Windows drive ({drive.letter})",
                        "The report did not include both free space and total capacity.",
                    )
                )
        elif (
            free is not None
            and total is not None
            and low
            and total >= limits.small_drive_gb
            and free < limits.data_drive_min_gb
        ):
            found.append(
                Finding(
                    "drive-space", "info", where, "Installs to this drive may fail when it fills up."
                )
            )
    if found or not r.drives:
        return found
    return [Finding("drive-space", "ok", "No low space detected on drives with reported capacity")]


def check_problem_reports(r: DxDiag) -> list[Finding]:
    if not r.wer:
        return [Finding("problem-reports", "ok", "No recent Windows problem reports")]
    graphics: Counter[str] = Counter()
    hardware: Counter[str] = Counter()
    other: Counter[str] = Counter()
    meanings: dict[str, str] = {}
    for w in r.wer:
        if w.event == "LiveKernelEvent":
            dump = lookup(w.p1)
            if dump.meaning:
                meanings[dump.label] = dump.meaning
            if dump.code in GRAPHICS:
                graphics[dump.label] += 1
            elif dump.code in HARDWARE:
                hardware[dump.label] += 1
            else:
                other[dump.label] += 1
        else:
            other[f"{w.event} ({w.p1})" if w.p1 else w.event] += 1

    def lines(counts: Counter[str]) -> str:
        parts = []
        for label, n in counts.most_common():
            meaning = f": {meanings[label]}" if label in meanings else ""
            parts.append(f"{label} x{n}{meaning}")
        return "\n".join(parts)

    found: list[Finding] = []
    if hardware:
        found.append(
            Finding(
                "problem-reports",
                "warn",
                "The hardware reported an error it could not correct",
                lines(hardware),
            )
        )
    if graphics:
        total = sum(graphics.values())
        found.append(
            Finding(
                "problem-reports",
                "warn",
                f"The graphics driver had trouble {_plural(total, 'time')} in recent problem reports",
                lines(graphics),
            )
        )
    if other:
        found.append(
            Finding(
                "problem-reports",
                "info",
                f"{_plural(sum(other.values()), 'other problem report')}",
                lines(other),
            )
        )
    return found


def analyze(r: DxDiag, limits: Limits | None = None) -> Report:
    limits = limits or Limits()
    findings = [
        *check_display_driver(r),
        *check_notes(r),
        *check_problem_reports(r),
        *check_refresh_rate(r, limits),
        *check_driver_age(r, limits),
        *check_memory(r, limits),
        *check_drive_space(r, limits),
    ]
    return Report(r, findings)

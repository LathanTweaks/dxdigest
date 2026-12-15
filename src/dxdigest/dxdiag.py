"""Read the text report that DxDiag saves (``dxdiag /t`` or "Save All Information")."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

MAX_BYTES = 50 * 1024 * 1024

_MODE = re.compile(r"(\d+)\s*x\s*(\d+)[^(]*(?:\([^)]*\)\s*)*?\((\d+(?:\.\d+)?)\s*Hz\)", re.IGNORECASE)
_SIZE = re.compile(r"([\d.,]+)\s*(MB|GB|TB)", re.IGNORECASE)
_DATE = re.compile(r"(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})")
_WER_SLOT = re.compile(r"^\+\+\+ WER(\d+) \+\+\+:?$")
_PARAM = re.compile(r"^P(\d+):\s?(.*)$")
_OK_PROBLEM_CODES = {"", "no problem", "unknown", "n/a"}


class DxDiagError(ValueError):
    """The input is not a DxDiag text report that DxDigest can read."""


@dataclass(frozen=True)
class Mode:
    width: int
    height: int
    hz: float

    @property
    def rate(self) -> str:
        """The refresh rate as people say it: 144 Hz, not 144.001 Hz, but 59.94 Hz stays."""
        nearest = round(self.hz)
        return f"{nearest} Hz" if abs(self.hz - nearest) < 0.01 else f"{self.hz:.3g} Hz"

    def __str__(self) -> str:
        return f"{self.width}x{self.height}, {self.rate}"


@dataclass(frozen=True)
class Display:
    name: str
    manufacturer: str
    dedicated_mb: int | None
    current: Mode | None
    native: Mode | None
    monitor: str
    driver_version: str
    driver_date: str
    problem_code: str
    hdr: str
    output: str

    @property
    def basic_driver(self) -> bool:
        """True when Windows is using its fallback driver instead of a real GPU driver."""
        return self.name.lower().startswith(("microsoft basic display", "microsoft basic render"))

    @property
    def has_problem_code(self) -> bool:
        return self.problem_code.strip().lower() not in _OK_PROBLEM_CODES


@dataclass(frozen=True)
class Drive:
    letter: str
    free_gb: float | None
    total_gb: float | None
    file_system: str
    model: str


@dataclass(frozen=True)
class WerReport:
    """One entry from the Windows Error Reporting list at the end of the report."""

    slot: int
    event: str
    params: tuple[str, ...]

    @property
    def p1(self) -> str:
        return self.params[0] if self.params else ""


@dataclass
class DxDiag:
    system: dict[str, str]
    notes: list[tuple[str, str]] = field(default_factory=list)
    displays: list[Display] = field(default_factory=list)
    drives: list[Drive] = field(default_factory=list)
    wer: list[WerReport] = field(default_factory=list)
    sections: list[str] = field(default_factory=list)

    def megabytes(self, key: str) -> int | None:
        return to_mb(self.system.get(key, ""))

    @property
    def page_file(self) -> tuple[int, int] | None:
        """(used, available) commit in MB from the "Page File" line."""
        sizes = _SIZE.findall(self.system.get("Page File", ""))
        if len(sizes) != 2:
            return None
        used, available = (to_mb(f"{n} {u}") for n, u in sizes)
        if used is None or available is None:
            return None
        return used, available

    @property
    def report_dates(self) -> list[date]:
        return parse_dates(self.system.get("Time of this report", ""))

    @property
    def system_drive(self) -> str:
        windows_dir = self.system.get("Windows Dir", "")
        return windows_dir[:2].upper() if windows_dir[1:2] == ":" else ""


def to_mb(text: str) -> int | None:
    """Read "16384MB RAM" or "10.3 GB" as megabytes."""
    m = _SIZE.search(text)
    if not m:
        return None
    number = float(m.group(1).replace(",", ""))
    scale = {"MB": 1, "GB": 1024, "TB": 1024 * 1024}[m.group(2).upper()]
    return round(number * scale)


def to_gb(text: str) -> float | None:
    mb = to_mb(text)
    return None if mb is None else round(mb / 1024, 1)


def parse_mode(text: str) -> Mode | None:
    """Read "3840 x 2160 (32 bit) (240Hz)" or "3840 x 2160(p) (59.997Hz)"."""
    m = _MODE.search(text)
    if not m:
        return None
    return Mode(int(m.group(1)), int(m.group(2)), float(m.group(3)))


def parse_dates(text: str) -> list[date]:
    """Every date that ``text`` could mean.

    DxDiag writes dates in the PC's regional format, and different lines of the
    same report can use different formats, so "11/10/2024" may be 10 November
    or 11 October. Callers that need one answer must handle both.
    """
    m = _DATE.search(text)
    if not m:
        return []
    a, b, c = m.groups()
    if len(a) == 4:
        orders = [(int(a), int(b), int(c))]
    else:
        year = int(c) + (2000 if len(c) <= 2 else 0)
        orders = [(year, int(a), int(b)), (year, int(b), int(a))]
    found: list[date] = []
    for year, month, day in orders:
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if candidate not in found:
            found.append(candidate)
    return found


def decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if len(data) > 1 and data[1:200:2].count(0) > 40:
        return data.decode("utf-16-le")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _is_rule(line: str) -> bool:
    stripped = line.strip()
    return len(stripped) >= 3 and set(stripped) == {"-"}


def split_sections(text: str) -> dict[str, list[str]]:
    """Map each section title to its lines. Titles are framed by lines of dashes."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    i = 0
    while i < len(lines):
        if (
            i + 2 < len(lines)
            and _is_rule(lines[i])
            and _is_rule(lines[i + 2])
            and lines[i + 1].strip()
            and not _is_rule(lines[i + 1])
        ):
            current = sections.setdefault(lines[i + 1].strip(), [])
            i += 3
            continue
        if current is not None:
            current.append(lines[i])
        i += 1
    return sections


def key_value(line: str) -> tuple[str, str] | None:
    key, sep, value = line.partition(":")
    if not sep or not key.strip():
        return None
    # A value such as "C:\Windows" has a colon too; keys never contain one and are
    # followed by ": " (or by ":" at the end of the line when the value is empty).
    if value and not value.startswith(" "):
        return None
    return key.strip(), value.strip()


def records(lines: list[str], start_key: str) -> list[dict[str, str]]:
    """Group "Key: value" lines into one dict per device. A device starts at ``start_key``.

    The first value of a key wins, so the indented "Component Drivers" lines under
    a display device do not replace the device's own driver details.
    """
    found: list[dict[str, str]] = []
    for line in lines:
        pair = key_value(line)
        if pair is None:
            continue
        key, value = pair
        if key == start_key:
            found.append({})
        if found:
            found[-1].setdefault(key, value)
    return found


def _monitor(fields: dict[str, str]) -> str:
    for key in ("Monitor Model", "Monitor Name"):
        value = fields.get(key, "")
        if value and value.lower() not in {"unknown", "n/a", "generic pnp monitor"}:
            return value
    return ""


def _display(fields: dict[str, str]) -> Display:
    return Display(
        name=fields.get("Card name", ""),
        manufacturer=fields.get("Manufacturer", ""),
        dedicated_mb=to_mb(fields.get("Dedicated Memory", "")),
        current=parse_mode(fields.get("Current Mode", "")),
        native=parse_mode(fields.get("Native Mode", "")),
        monitor=_monitor(fields),
        driver_version=fields.get("Driver Version", ""),
        driver_date=fields.get("Driver Date/Size", "").split(",")[0].split(" ")[0].strip(),
        problem_code=fields.get("Device Problem Code", ""),
        hdr=fields.get("HDR Support", ""),
        output=fields.get("Output Type", ""),
    )


def _drive(fields: dict[str, str]) -> Drive:
    return Drive(
        letter=fields.get("Drive", ""),
        free_gb=to_gb(fields.get("Free Space", "")),
        total_gb=to_gb(fields.get("Total Space", "")),
        file_system=fields.get("File System", ""),
        model=fields.get("Model", ""),
    )


def _wer(lines: list[str]) -> list[WerReport]:
    found: list[WerReport] = []
    slot: int | None = None
    event = ""
    params: dict[int, str] = {}

    def finish() -> None:
        if slot is not None and event:
            count = max(params, default=0)
            found.append(WerReport(slot, event, tuple(params.get(n, "") for n in range(1, count + 1))))

    for raw in lines:
        line = raw.strip()
        m = _WER_SLOT.match(line)
        if m:
            finish()
            slot, event, params = int(m.group(1)), "", {}
            continue
        if slot is None:
            continue
        if line.startswith("Event Name:"):
            event = line.partition(":")[2].strip()
            continue
        p = _PARAM.match(line)
        if p:
            params[int(p.group(1))] = p.group(2).strip()
    finish()
    return found


def parse(text: str) -> DxDiag:
    stripped = text.lstrip("\ufeff \t\r\n")
    if stripped.startswith(("<?xml", "<DxDiag")):
        raise DxDiagError(
            "This is DxDiag's XML format. Save the report as text instead: dxdiag /t DxDiag.txt"
        )
    sections = split_sections(text)
    info = sections.get("System Information")
    if info is None:
        raise DxDiagError(
            "No 'System Information' section found. DxDigest reads the English text report "
            "that DxDiag saves with 'Save All Information' or dxdiag /t."
        )
    system = dict(pair for line in info if (pair := key_value(line)))
    if "Operating System" not in system:
        raise DxDiagError("The 'System Information' section has no 'Operating System' line.")
    notes = [pair for line in sections.get("DxDiag Notes", []) if (pair := key_value(line))]
    return DxDiag(
        system=system,
        notes=notes,
        displays=[_display(r) for r in records(sections.get("Display Devices", []), "Card name")],
        drives=[_drive(r) for r in records(sections.get("Disk & DVD/CD-ROM Drives", []), "Drive")],
        wer=_wer(sections.get("Diagnostics", [])),
        sections=list(sections),
    )


def read(path: str | Path) -> DxDiag:
    p = Path(path)
    size = p.stat().st_size
    if size > MAX_BYTES:
        raise DxDiagError(f"{p.name} is {size // (1024 * 1024)} MB; DxDiag reports are far smaller.")
    return parse(decode(p.read_bytes()))

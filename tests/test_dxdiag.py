from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from helpers import FIXTURES, make, report

from dxdigest.dxdiag import (
    DxDiagError,
    decode,
    key_value,
    parse,
    parse_dates,
    parse_mode,
    read,
    records,
    split_sections,
    to_mb,
)


def test_sections_are_split_on_dashed_titles() -> None:
    text = make(
        {"System Information": ["Machine name: PC"], "DxDiag Notes": ["Input Tab: No problems found."]}
    )
    sections = split_sections(text)
    assert list(sections) == ["System Information", "DxDiag Notes"]
    assert "Machine name: PC" in sections["System Information"]


def test_title_rules_may_be_longer_than_the_title() -> None:
    # Real reports frame "Diagnostics" with 15 dashes.
    text = make({}) + "\n---------------\nDiagnostics\n---------------\n+++ WER0 +++:\nNo Data\n"
    assert "Diagnostics" in split_sections(text)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("      Time of this report: 1/22/2025, 23:28:38", ("Time of this report", "1/22/2025, 23:28:38")),
        (r"         Driver Name: C:\Windows\x.dll", ("Driver Name", r"C:\Windows\x.dll")),
        (
            "Hardware Scheduling: Supported:False Enabled:False ",
            ("Hardware Scheduling", "Supported:False Enabled:False"),
        ),
        ("   Component Drivers: ", ("Component Drivers", "")),
        ("Other Files:", ("Other Files", "")),
        (r"C:\Windows\System32\example.dll", None),
        ("no colon here", None),
    ],
)
def test_key_value(line: str, expected: tuple[str, str] | None) -> None:
    assert key_value(line) == expected


def test_records_keep_the_first_value_of_each_key() -> None:
    lines = ["Card name: A", "Driver Version: 1.0", "   Driver Version: Unknown", "", "Card name: B"]
    assert records(lines, "Card name") == [{"Card name": "A", "Driver Version": "1.0"}, {"Card name": "B"}]


@pytest.mark.parametrize(
    ("text", "mb"),
    [("16384MB RAM", 16384), ("10.3 GB", 10547), ("1.5 TB", 1572864), ("1,024 MB", 1024), ("n/a", None)],
)
def test_to_mb(text: str, mb: int | None) -> None:
    assert to_mb(text) == mb


@pytest.mark.parametrize(
    ("text", "width", "height", "hz", "shown"),
    [
        ("3840 x 2160 (32 bit) (240Hz)", 3840, 2160, 240.0, "3840x2160, 240 Hz"),
        ("3840 x 2160(p) (59.997Hz)", 3840, 2160, 59.997, "3840x2160, 60 Hz"),
        ("1920 x 1080(i) (59.940Hz)", 1920, 1080, 59.94, "1920x1080, 59.9 Hz"),
    ],
)
def test_parse_mode(text: str, width: int, height: int, hz: float, shown: str) -> None:
    mode = parse_mode(text)
    assert mode is not None
    assert (mode.width, mode.height, mode.hz) == (width, height, hz)
    assert str(mode) == shown


def test_parse_mode_unknown() -> None:
    assert parse_mode("Unknown") is None


@pytest.mark.parametrize(
    ("text", "dates"),
    [
        ("12/21/2012 12:52:22", [date(2012, 12, 21)]),
        ("22-07-2026 05:30:00", [date(2026, 7, 22)]),
        ("11/10/2024", [date(2024, 11, 10), date(2024, 10, 11)]),
        ("5/5/2024", [date(2024, 5, 5)]),
        ("2026-11-02, 16:40:03", [date(2026, 11, 2)]),
        ("10.11.24", [date(2024, 10, 11), date(2024, 11, 10)]),
        ("13/13/2024", []),
        ("Unknown", []),
    ],
)
def test_parse_dates_returns_every_reading(text: str, dates: list[date]) -> None:
    assert parse_dates(text) == dates


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-8-sig", "cp1252"])
def test_decode(encoding: str) -> None:
    text = "Card name: Caf\u00e9 Graphics " * 20
    assert decode(text.encode(encoding)).lstrip("\ufeff") == text


def test_xml_reports_get_a_helpful_error() -> None:
    with pytest.raises(DxDiagError, match="dxdiag /t"):
        parse('<?xml version="1.0"?><DxDiag></DxDiag>')


def test_other_text_is_refused() -> None:
    with pytest.raises(DxDiagError, match="System Information"):
        parse("hello\nworld\n")


def test_system_information_needs_an_os_line() -> None:
    with pytest.raises(DxDiagError, match="Operating System"):
        parse("------------------\nSystem Information\n------------------\nMachine name: PC\n")


def test_huge_files_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("dxdigest.dxdiag.MAX_BYTES", 10)
    big = tmp_path / "big.txt"
    big.write_text("x" * 100)
    with pytest.raises(DxDiagError, match="far smaller"):
        read(big)


def test_wer_entries() -> None:
    r = report(
        {
            "Diagnostics": [
                "Windows Error Reporting:",
                "+++ WER0 +++:",
                "Fault bucket , type 0",
                "Event Name: LiveKernelEvent",
                "Problem signature:",
                "P1: 141",
                "P2: ffff",
                "P3: ",
                "+++ WER1 +++:",
                "No Data",
                "+++ WER2 +++:",
                "Event Name: APPCRASH",
                "P1: Game.exe",
            ]
        }
    )
    assert [(w.slot, w.event, w.p1, w.params) for w in r.wer] == [
        (0, "LiveKernelEvent", "141", ("141", "ffff", "")),
        (2, "APPCRASH", "Game.exe", ("Game.exe",)),
    ]


def test_gaming_fixture() -> None:
    r = read(FIXTURES / "gaming-pc.txt")
    assert r.system["Operating System"].startswith("Windows 11 Home 64-bit")
    assert r.megabytes("Memory") == 32768
    assert r.page_file == (21000, 17000)
    assert r.system_drive == "C:"
    assert r.report_dates == [date(2026, 3, 14)]
    [gpu] = r.displays
    assert gpu.name == "Example GeForce RTX 9060"
    assert gpu.driver_version == "32.0.15.6094"  # not the "Unknown" of a component driver
    assert gpu.driver_date == "1/9/2026"
    assert gpu.monitor == "VG27EXAMPLE"
    assert [d.letter for d in r.drives] == ["C:", "D:"]
    assert len(r.wer) == 4


def test_utf16_fixture() -> None:
    r = read(FIXTURES / "office-pc-utf16.txt")
    assert r.displays[0].basic_driver
    assert r.displays[0].monitor == ""  # "Unknown" and "Generic PnP Monitor" are not names
    assert r.wer == []

from __future__ import annotations

from helpers import FIXTURES, report

from dxdigest.checks import Finding, Limits, analyze
from dxdigest.dxdiag import read
from dxdigest.livedumps import lookup


def findings(r: object, check: str) -> list[Finding]:
    return [f for f in analyze(r).findings if f.check == check]  # type: ignore[arg-type]


def display(**fields: str) -> list[str]:
    base = {"Card name": "Example GPU", "Device Problem Code": "No Problem"}
    base.update(fields)
    return [f"{k}: {v}" for k, v in base.items()]


def test_gaming_pc_verdict_and_order() -> None:
    result = analyze(read(FIXTURES / "gaming-pc.txt"))
    assert result.verdict == "warn"
    statuses = [f.status for f in result.sorted()]
    assert statuses == sorted(statuses, key=["fail", "warn", "info", "ok"].index)
    titles = [f.title for f in result.findings if f.status == "warn"]
    assert "VG27EXAMPLE runs at 60 Hz, below its preferred 144 Hz" in titles
    assert "The Windows drive is nearly full: C: has 8.4 GB free of 465.1 GB" in titles
    assert "The graphics driver had trouble 3 times in recent problem reports" in titles


def test_office_pc_fails() -> None:
    result = analyze(read(FIXTURES / "office-pc-utf16.txt"))
    assert result.verdict == "fail"
    assert result.sorted()[0].title == "No graphics driver is installed (Microsoft Basic Display Adapter)"
    assert any(f.title.startswith("32-bit Windows can use only about 4 GB") for f in result.findings)
    # The basic driver's 2006 date is not reported as an old driver.
    assert not [f for f in result.findings if f.check == "gpu-driver-age"]


def test_healthy_laptop_is_ok() -> None:
    result = analyze(read(FIXTURES / "healthy-laptop.txt"))
    assert result.verdict == "ok"
    assert {f.status for f in result.findings} == {"ok"}


def test_no_display_device_is_a_warning() -> None:
    [f] = findings(report({}), "display-driver")
    assert f.status == "warn"


def test_device_problem_code_fails() -> None:
    r = report({"Display Devices": display(**{"Device Problem Code": "Code 43"})})
    [f] = findings(r, "display-driver")
    assert (f.status, f.title) == ("fail", "Windows reports a problem with Example GPU: Code 43")


def test_dxdiag_notes() -> None:
    r = report({"DxDiag Notes": ["Display Tab 1: No problems found.", "Sound Tab 1: Device disabled."]})
    [f] = findings(r, "dxdiag-notes")
    assert (f.status, f.title, f.detail) == (
        "warn",
        "DxDiag reports a problem on Sound Tab 1",
        "Device disabled.",
    )
    assert findings(report({}), "dxdiag-notes")[0].status == "info"


def test_refresh_rate_within_tolerance_is_fine() -> None:
    r = report(
        {
            "Display Devices": display(
                **{
                    "Current Mode": "2560 x 1440 (32 bit) (144Hz)",
                    "Native Mode": "2560 x 1440(p) (144.912Hz)",
                }
            )
        }
    )
    [f] = findings(r, "refresh-rate")
    assert f.status == "ok"


def test_refresh_rate_above_preferred_is_fine() -> None:
    # The preferred mode is often 60 Hz on a monitor that can go much higher.
    r = report(
        {
            "Display Devices": display(
                **{"Current Mode": "3840 x 2160 (32 bit) (240Hz)", "Native Mode": "3840 x 2160(p) (59.997Hz)"}
            )
        }
    )
    assert findings(r, "refresh-rate")[0].status == "ok"


def test_refresh_rate_unknown_mode() -> None:
    r = report({"Display Devices": display(**{"Current Mode": "Unknown"})})
    assert findings(r, "refresh-rate")[0].status == "info"


def _age(report_time: str, driver_date: str) -> list[Finding]:
    r = report(
        {
            "System Information": [f"Time of this report: {report_time}"],
            "Display Devices": display(
                **{"Driver Version": "1.0", "Driver Date/Size": f"{driver_date} 00:00:00, 10 bytes"}
            ),
        }
    )
    return findings(r, "gpu-driver-age")


def test_old_driver_warns() -> None:
    [f] = _age("8/18/2015, 18:25:49", "12/21/2012")
    assert f.status == "warn"
    assert f.title == "The Example GPU driver is over 2 years older than the report"


def test_recent_driver_is_ok() -> None:
    assert _age("3/14/2026, 21:05:11", "1/9/2026")[0].status == "ok"


def test_ambiguous_dates_give_the_driver_the_benefit_of_the_doubt() -> None:
    # 2/1/2024 could be 1 February or 2 January; the report could be 3 January or 1 March 2026.
    # The youngest reading (about 23 months) is under two years.
    assert _age("1/3/2026, 10:00:00", "2/1/2024")[0].status == "ok"


def test_unreadable_driver_date_is_skipped() -> None:
    assert _age("1/3/2026, 10:00:00", "Unknown") == []


def test_memory_gap() -> None:
    r = report({"System Information": ["Memory: 16384MB RAM", "Available OS Memory: 8064MB RAM"]})
    [f] = findings(r, "memory")
    assert (f.status, f.title) == ("warn", "Windows can use 8064 MB of the 16384 MB installed")


def test_commit_nearly_full() -> None:
    r = report(
        {
            "System Information": [
                "Memory: 16384MB RAM",
                "Available OS Memory: 16380MB RAM",
                "Page File: 32758MB used, 3609MB available",
            ]
        }
    )
    [f] = findings(r, "memory")
    assert f.title == "Memory was nearly full when the report was taken"


def test_memory_fine() -> None:
    r = report(
        {
            "System Information": [
                "Memory: 16384MB RAM",
                "Available OS Memory: 16300MB RAM",
                "Page File: 9000MB used, 14000MB available",
            ]
        }
    )
    assert findings(r, "memory")[0].status == "ok"


def _drives(*lines: str) -> list[Finding]:
    return findings(
        report({"System Information": [r"Windows Dir: C:\Windows"], "Disk & DVD/CD-ROM Drives": list(lines)}),
        "drive-space",
    )


def test_small_system_drive_warns_on_absolute_space() -> None:
    [f] = _drives("Drive: C:", "Free Space: 12.0 GB", "Total Space: 100.0 GB")
    assert f.status == "warn"


def test_missing_system_drive_free_space_is_not_a_pass() -> None:
    [f] = _drives("Drive: C:", "Free Space: Unknown", "Total Space: 500 GB")
    assert f.status == "info"
    assert "Could not fully assess free space" in f.title


def test_known_low_system_drive_space_warns_without_total() -> None:
    [f] = _drives("Drive: C:", "Free Space: 0 GB", "Total Space: Unknown")
    assert f.status == "warn"
    assert "C: has 0 GB free" in f.title


def test_data_drive_nearly_full_is_info() -> None:
    [f] = _drives("Drive: D:", "Free Space: 20.0 GB", "Total Space: 931.5 GB")
    assert (f.status, f.title) == ("info", "D: has 20 GB free of 931.5 GB")


def test_big_data_drive_with_plenty_left_is_fine() -> None:
    # 300 GB free is under 10% of 4 TB but not worth a mention.
    assert _drives("Drive: D:", "Free Space: 300.0 GB", "Total Space: 3726.0 GB")[0].status == "ok"


def test_small_partitions_and_optical_drives_are_ignored() -> None:
    found = _drives("Drive: R:", "Free Space: 0.8 GB", "Total Space: 1.0 GB", "", "Drive: F:", "Model: DVD")
    assert [f.status for f in found] == ["ok"]


def test_problem_reports() -> None:
    lines = [
        "+++ WER0 +++:",
        "Event Name: LiveKernelEvent",
        "P1: 1b8",
        "+++ WER1 +++:",
        "Event Name: LiveKernelEvent",
        "P1: 124",
        "+++ WER2 +++:",
        "Event Name: LiveKernelEvent",
        "P1: a1000001",
        "+++ WER3 +++:",
        "Event Name: LiveKernelEvent",
        "P1: ",
        "+++ WER4 +++:",
        "Event Name: MoAppHang",
        "P1: example.photos",
    ]
    found = findings(report({"Diagnostics": lines}), "problem-reports")
    assert [(f.status, f.title) for f in found] == [
        ("warn", "The hardware reported an error it could not correct"),
        ("warn", "The graphics driver had trouble 1 time in recent problem reports"),
        ("info", "3 other problem reports"),
    ]
    assert (
        "VIDEO_MINIPORT_BLACK_SCREEN_LIVEDUMP x1: the graphics driver recorded a black screen"
        in found[1].detail
    )
    assert found[2].detail == (
        "LiveKernelEvent 0xA1000001 x1\nLiveKernelEvent (no code recorded) x1\nMoAppHang (example.photos) x1"
    )


def test_lookup() -> None:
    assert lookup("141").name == "VIDEO_ENGINE_TIMEOUT_DETECTED"
    assert lookup("0x1A8").code == 0x1A8
    assert lookup("zz").code is None


def test_limits_can_be_changed() -> None:
    r = read(FIXTURES / "gaming-pc.txt")
    titles = [f.title for f in analyze(r, Limits(refresh_tolerance_hz=100)).findings]
    assert not any("below its preferred" in t for t in titles)

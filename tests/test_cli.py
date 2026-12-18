from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import FIXTURES, make

from dxdigest import __version__, live
from dxdigest.cli import main

GAMING = str(FIXTURES / "gaming-pc.txt")
OFFICE = str(FIXTURES / "office-pc-utf16.txt")
PRIVATE = ["GAMING-RIG-7", "0A1B2C3D-1111", "FRONT-DESK", "9F8E7D6C", "STUDENT-LAPTOP", "12345678-90AB"]


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    code = main(list(args))
    return code, capsys.readouterr().out


def test_text(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = run(capsys, GAMING)
    assert code == 0
    assert out.startswith("DxDigest: Some things are worth a look\n\n[WARN] ")
    assert "    Graphics: Example GeForce RTX 9060, 7.8 GB dedicated memory, driver 32.0.15.6094" in out
    assert "VG27EXAMPLE: 2560x1440, 60 Hz (preferred 2560x1440, 144 Hz)" in out
    assert "[OK] DxDiag's own checks found no problems" in out
    assert (
        "       LiveKernelEvent 0x141 VIDEO_ENGINE_TIMEOUT_DETECTED x2: the graphics card stopped responding"
        " and Windows reset it\n       LiveKernelEvent 0x117" in out
    )


def test_problems_only(capsys: pytest.CaptureFixture[str]) -> None:
    _, out = run(capsys, "--problems-only", GAMING)
    assert "[OK]" not in out
    _, out = run(capsys, "--problems-only", str(FIXTURES / "healthy-laptop.txt"))
    assert out.startswith("DxDigest: No problems found\n\n     Windows:")


@pytest.mark.parametrize("fixture", ["gaming-pc.txt", "office-pc-utf16.txt", "healthy-laptop.txt"])
@pytest.mark.parametrize("fmt", [[], ["--json"], ["--markdown"]])
def test_machine_name_and_id_never_appear(
    capsys: pytest.CaptureFixture[str], fixture: str, fmt: list[str]
) -> None:
    _, out = run(capsys, *fmt, str(FIXTURES / fixture))
    for secret in PRIVATE:
        assert secret not in out


@pytest.mark.parametrize("fmt", [[], ["--json"], ["--markdown"]])
def test_drive_summary_when_one_capacity_field_is_missing(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, fmt: list[str]
) -> None:
    sample = tmp_path / "DxDiag.txt"
    sample.write_text(
        make(
            {
                "System Information": [r"Windows Dir: C:\Windows"],
                "Disk & DVD/CD-ROM Drives": [
                    "Drive: C:",
                    "Total Space: 500 GB",
                    "Drive: D:",
                    "Free Space: 0 GB",
                ],
            }
        ),
        encoding="utf-8",
    )
    code, output = run(capsys, *fmt, str(sample))
    assert code == 0
    assert "Free space unknown (500 GB total)" in output
    assert "0 GB free (total capacity unknown)" in output
    assert "Could not fully assess free space on the Windows drive (C:)" in output


@pytest.mark.parametrize("fmt", [[], ["--json"], ["--markdown"]])
def test_share_omits_private_details_without_losing_diagnostic_findings(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, fmt: list[str]
) -> None:
    sample = tmp_path / "DxDiag.txt"
    note_path = r"C:\Users\ExamplePerson\Desktop\private-project.txt"
    sample.write_text(
        make(
            {
                "System Information": [
                    "Machine name: TEST-SHARE-PC",
                    "Machine Id: TEST-SHARE-ID",
                    "Time of this report: 3/14/2026, 21:05:11",
                ],
                "DxDiag Notes": [f"CustomCheck: See {note_path}"],
                "Display Devices": ["Card name: Example GPU", "Driver Version: 5.2.1"],
                "Diagnostics": [
                    "+++ WER0 +++:",
                    "Event Name: APPCRASH",
                    "P1: PrivateApp.exe",
                    "+++ WER1 +++:",
                    "Event Name: LiveKernelEvent",
                    "P1: 141",
                ],
            }
        ),
        encoding="utf-8",
    )
    options = ["--fail-on", "warn", *fmt, str(sample)]
    normal_code, normal = run(capsys, *options)
    share_code, shared = run(capsys, "--share", *options)

    assert share_code == normal_code == 1
    for value in ("ExamplePerson", "CustomCheck", "PrivateApp.exe", "21:05:11"):
        assert value in normal
        assert value not in shared
    for value in ("TEST-SHARE-PC", "TEST-SHARE-ID"):
        assert value not in normal
        assert value not in shared
    assert "1 other problem report" in shared
    assert "LiveKernelEvent 0x141 VIDEO_ENGINE_TIMEOUT_DETECTED" in shared
    assert "Example GPU" in shared
    assert "5.2.1" in shared


def test_json(capsys: pytest.CaptureFixture[str]) -> None:
    _, out = run(capsys, "--json", OFFICE)
    data = json.loads(out)
    assert data["tool"] == f"dxdigest {__version__}"
    assert data["verdict"] == "fail"
    assert data["summary"]["Memory"] == "8 GB (3 GB usable)"
    assert data["findings"][0]["check"] == "display-driver"


def test_markdown(capsys: pytest.CaptureFixture[str]) -> None:
    _, out = run(capsys, "--markdown", OFFICE)
    assert out.startswith("**DxDigest: Problems found that need fixing**\n\n- **FAIL** No graphics driver")
    assert "| Drive C | 61.2 GB free of 237.9 GB |" in out
    assert "Machine name and ID left out." in out
    _, out = run(capsys, "--markdown", GAMING)
    assert "and Windows reset it; LiveKernelEvent 0x117" in out


@pytest.mark.parametrize(("fail_on", "expected"), [("never", 0), ("fail", 0), ("warn", 1)])
def test_fail_on(capsys: pytest.CaptureFixture[str], fail_on: str, expected: int) -> None:
    assert run(capsys, "--fail-on", fail_on, GAMING)[0] == expected


def test_fail_on_fail(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "--fail-on", "fail", OFFICE)[0] == 1


def test_stdin(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    data = Path(OFFICE).read_bytes()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    code, out = run(capsys, "-")
    assert code == 0 and "No graphics driver" in out


def test_errors_exit_2(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    bad = tmp_path / "notes.txt"
    bad.write_text("shopping list\n")
    assert main([str(bad)]) == 2
    assert main([str(tmp_path / "missing.txt")]) == 2
    assert "dxdigest:" in capsys.readouterr().err


def test_no_file_off_windows(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    assert main([]) == 2
    assert "needs Windows" in capsys.readouterr().err


def test_live_run_with_a_fake_dxdiag(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(cmd)
        Path(cmd[2]).write_bytes(Path(GAMING).read_bytes())
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(live.subprocess, "run", fake_run)
    monkeypatch.setattr(live.time, "sleep", lambda _: None)
    code, out = run(capsys)
    assert code == 0 and "VG27EXAMPLE" in out
    [cmd] = calls
    assert cmd[0].lower().endswith("dxdiag.exe")
    assert cmd[1:2] == ["/t"]
    assert not Path(cmd[2]).exists()  # the temporary report is deleted


def test_live_run_gives_up_when_no_report_appears(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(live.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(live.time, "sleep", lambda _: None)
    with pytest.raises(live.DxDiagError, match="did not finish"):
        live.run(timeout=0.05)


@pytest.mark.skipif(sys.platform != "win32", reason="runs the real DxDiag, which only exists on Windows")
def test_real_dxdiag(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = run(capsys, "--json")
    assert code == 0
    data = json.loads(out)
    assert data["summary"]["Windows"]


def test_module_entry_point() -> None:
    proc = subprocess.run([sys.executable, "-m", "dxdigest", "--version"], capture_output=True, text=True)
    assert proc.stdout.strip() == f"dxdigest {__version__}"

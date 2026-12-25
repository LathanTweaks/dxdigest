from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from dxdigest.cli import main as cli_main
from dxdigest.gui import main, run_report, save_report

FIXTURE = Path(__file__).parent / "fixtures" / "gaming-pc.txt"


def test_desktop_report_matches_cli_and_retains_privacy(capsys: pytest.CaptureFixture[str]) -> None:
    result = run_report(str(FIXTURE))
    for fmt, output in (([], result.text), (["--markdown"], result.markdown), (["--json"], result.json)):
        assert cli_main(["--share", *fmt, str(FIXTURE)]) == 0
        assert capsys.readouterr().out == output
        for private in ("GAMING-RIG-7", "0A1B2C3D-1111", "ExampleGame.exe"):
            assert private not in output
    assert "LiveKernelEvent 0x141" in result.text
    assert isinstance(json.loads(result.json), dict)


def test_desktop_reports_invalid_input(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        run_report(str(tmp_path / "missing.txt"))


def test_desktop_opens_report_and_saves_visible_result(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tk = pytest.importorskip("tkinter")
    from tkinter import filedialog, ttk

    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("No graphical display; headless report tests still run.")
    window.withdraw()
    monkeypatch.setattr(tk, "Tk", lambda: window)
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **kw: str(FIXTURE))
    exported = tmp_path / "report.txt"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **kw: str(exported))
    deadline = time.monotonic() + 12
    failures: list[str] = []

    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from descendants(child)

    def button(label):
        return next(
            widget
            for widget in descendants(window)
            if isinstance(widget, ttk.Button) and widget.cget("text").startswith(label)
        )

    def finish() -> None:
        try:
            preview = next(widget for widget in descendants(window) if isinstance(widget, tk.Text))
            visible = preview.get("1.0", "end-1c")
            if "LiveKernelEvent 0x141" not in visible:
                if time.monotonic() < deadline:
                    window.after(50, finish)
                    return
                raise AssertionError(f"report did not load: {visible[:120]}")
            button("Save as").invoke()
            assert exported.read_text(encoding="utf-8") == visible
        except Exception as exc:
            failures.append(str(exc))
        window.destroy()

    def begin() -> None:
        try:
            button("Open").invoke()
        except Exception as exc:
            failures.append(str(exc))
            window.destroy()
        else:
            window.after(50, finish)

    window.after(0, begin)
    assert main() == 0
    assert not failures, failures
    assert exported.is_file()


def test_export_protects_loaded_input_and_hardlinks(tmp_path: Path) -> None:
    source = tmp_path / "original-report.txt"
    original = FIXTURE.read_bytes()
    source.write_bytes(original)
    result = run_report(str(source))
    with pytest.raises(ValueError, match="original input file"):
        save_report(result, source)
    alias = tmp_path / "hardlink.txt"
    os.link(source, alias)
    with pytest.raises(ValueError, match="original input file"):
        save_report(result, alias)
    assert source.read_bytes() == original
    assert alias.read_bytes() == original

    # Replacing unrelated output files is still supported after Save As confirmation.
    exported = tmp_path / "output.txt"
    exported.write_text("old export", encoding="utf-8")
    save_report(result, exported)
    assert exported.read_text(encoding="utf-8") == result.text
    assert source.read_bytes() == original


def test_export_protects_input_through_symlink(tmp_path: Path) -> None:
    source = tmp_path / "original-report.txt"
    original = FIXTURE.read_bytes()
    source.write_bytes(original)
    result = run_report(str(source))
    alias = tmp_path / "symlink.txt"
    try:
        alias.symlink_to(source)
    except OSError as exc:
        pytest.skip(f"Symlink creation unavailable: {exc}")
    with pytest.raises(ValueError, match="original input file"):
        save_report(result, alias)
    assert alias.is_symlink()
    assert source.read_bytes() == original

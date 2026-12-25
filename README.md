# DxDigest

[![CI](https://github.com/LathanTweaks/dxdigest/actions/workflows/ci.yml/badge.svg)](https://github.com/LathanTweaks/dxdigest/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**"Post your DxDiag" is the first reply on most PC help forums. DxDigest turns
that 70 KB report into a short summary with the problems first, and leaves out
the machine name and Machine Id. Use share mode before posting it publicly.**

A DxDiag report has the answer to many "why does my game stutter or crash"
questions, buried in hundreds of lines: a monitor left at 60 Hz, no graphics
driver installed, a nearly full Windows drive, or the graphics driver resetting
over and over. DxDigest reads it and says what matters.

```text
$ dxdigest --problems-only tests/fixtures/gaming-pc.txt
DxDigest: Some things are worth a look

[WARN] The graphics driver had trouble 3 times in recent problem reports
       LiveKernelEvent 0x141 VIDEO_ENGINE_TIMEOUT_DETECTED x2: the graphics card stopped responding and Windows reset it
       LiveKernelEvent 0x117 VIDEO_TDR_TIMEOUT_DETECTED x1: the graphics driver stopped responding and Windows reset it
[WARN] VG27EXAMPLE runs at 60 Hz, below its preferred 144 Hz
       Windows display settings, under Advanced display, let you choose the refresh rate.
[WARN] The Windows drive is nearly full: C: has 8.4 GB free of 465.1 GB
       Windows updates, the page file and game installs can fail when it runs out.
[INFO] 1 other problem report
       APPCRASH (ExampleGame.exe) x1

     Windows: Windows 11 Home 64-bit (10.0, Build 26100) (26100.ge_release.240331-1435)
          PC: Example Computers Example Tower 5
   Processor: Example Core 8-Core Processor (16 CPUs), ~3.8GHz
      Memory: 32 GB (31.8 GB usable)
    Graphics: Example GeForce RTX 9060, 7.8 GB dedicated memory, driver 32.0.15.6094, dated 1/9/2026; VG27EXAMPLE: 2560x1440, 60 Hz (preferred 2560x1440, 144 Hz)
     DirectX: DirectX 12
     Drive C: 8.4 GB free of 465.1 GB
     Drive D: 702 GB free of 931.5 GB
Report taken: 3/14/2026, 21:05:11
```

That output comes from [`tests/fixtures/gaming-pc.txt`](tests/fixtures/gaming-pc.txt),
a made-up report written by [`generate.py`](tests/fixtures/generate.py). A
test checks that this example matches what DxDigest prints.

## What it checks

- **No graphics driver**: Windows is using the Microsoft Basic Display Adapter.
- **Device problem codes** Windows reports for a graphics card.
- **DxDiag's own notes**, when they report something other than "No problems found".
- **Graphics driver resets and black screens** in the recent Windows problem
  reports, with each code named and explained, plus other problem reports.
- **A display running below its preferred refresh rate**, the classic 144 Hz
  monitor left at 60 Hz, and resolutions below native.
- **Graphics drivers** two or more years older than the report.
- **Memory**: 32-bit Windows on more than 4 GB, memory Windows cannot use, and
  memory nearly full when the report was taken.
- **Drive space** on the Windows drive and other drives.

Each check is described in [docs/checks.md](docs/checks.md).

## Desktop app (no terminal for daily use)

On Windows, install Python 3.10+ with Tcl/Tk support, then use GitHub’s **Code → Download ZIP** button, extract it and double-click `DxDigest.pyw`. The app runs directly from the extracted folder; it needs no account, internet connection or extra Python packages. If Windows asks how to open it, choose Python's windowed launcher (`pythonw.exe`).

If you installed the package, launch `dxdigest-gui` (the Windows `dxdigest-gui.exe` launcher in your Python Scripts or pipx bin directory can also be opened from File Explorer and given a desktop shortcut). On Linux, install your distribution's Tk support (often `python3-tk`).

Choose **Open DxDiag report** for a saved text file or **Scan this PC** on Windows. Use the passed-checks option for your next scan; JSON still contains all findings. The scan runs in the background; the window stays responsive. Copy the report or save it as text, Markdown or JSON. The desktop app always uses reduced-detail share mode. It does not anonymize hardware information; review before sharing. No report is uploaded. The original command-line interface remains available for scripts.

## Install

DxDigest needs Python 3.10 or newer and has no dependencies.

```bash
pipx install git+https://github.com/LathanTweaks/dxdigest
```

## Use

On Windows, with no file, DxDigest runs DxDiag itself and reads the report.
This takes up to a minute and changes nothing.

```bash
dxdigest                      # run DxDiag on this PC
dxdigest DxDiag.txt           # a saved report, on any system
dxdigest --share --markdown DxDiag.txt   # for a forum, Reddit or Discord
dxdigest --json DxDiag.txt       # for scripts
```

To save a report yourself: press Win+R, type `dxdiag`, wait for the green bar
to finish and click **Save All Information**. Or run `dxdiag /t DxDiag.txt`.

| Option | Effect |
|---|---|
| `--problems-only` | Leave out the checks that passed |
| `--markdown`, `--json` | Other output formats |
| `--share` | Hide report time, raw notes and individual other Windows problem reports |
| `--fail-on warn` or `fail` | Exit with code 1 when the verdict is at least that bad |
| `-` as the file | Read the report from standard input |

Exit codes: 0 done, 1 the verdict reached `--fail-on`, 2 the report could not be read.

## Privacy

For a public support post, generate a shorter report and review it before sharing:

```bash
dxdigest --share --markdown DxDiag.txt > dxdigest-share.md
```

Share mode omits the exact report time, raw DxDiag notes, and individual
details from the other Windows problem reports (which can include application
names). It keeps findings, their severity, graphics and hardware crash codes,
and hardware and driver details. It works with text, Markdown, and JSON.
For example, the demo report shows `1 other problem report` without naming
`ExampleGame.exe`, but still names graphics error `0x141`.

The machine name and Machine Id fields are omitted in all modes. Share mode
reduces what is exposed; it does not anonymize the report. Read the output
before posting and remove anything you don't want to disclose. DxDigest
does not upload your report.

## Limits

- Only the English text report is read. DxDiag's XML format (`/x`) and
  reports from Windows in other languages are not supported yet ([roadmap](ROADMAP.md)).
- DxDiag writes dates in the PC's regional format, so `11/10/2024` can be
  10 November or 11 October. DxDigest considers both and only calls a driver
  old when every reading is old.
- "Preferred refresh rate" is the monitor's native mode as DxDiag reports it.
  Many monitors support higher rates than their preferred one, which DxDiag
  does not show, so DxDigest cannot tell you that a monitor could go faster.
- DxDiag lists at most 10 recent problem reports. They show what happened, not
  why: a graphics driver reset can come from the driver, the game, an
  overclock, heat or the power supply.

## What has been tested

| Area | Status |
|---|---|
| Parser, checks, reports and CLI: 89 tests on Python 3.10–3.13, Linux and Windows | VERIFIED in CI |
| Real DxDiag reports from Windows 8, 10 and 11, read for format study (not included in this repository) | VERIFIED by hand: parsed without errors, findings checked against the files |
| UTF-16, UTF-8 and Windows-1252 reports, CRLF and LF line endings | VERIFIED with made-up reports |
| Running DxDiag with a simulated `dxdiag.exe` | VERIFIED |
| Running the real DxDiag | VERIFIED in CI on GitHub's Windows runner (`test_real_dxdiag`) |
| macOS | UNVERIFIED (not in CI) |

If DxDigest misreads your report, please review the `--share --json` output
and include only the relevant lines in your issue.

## Related projects

[dxdiag-parser](https://github.com/seekflare/dxdiag-parser) and
[pydxdiag](https://pypi.org/project/pydxdiag/) turn a DxDiag report into data
for programs. DxDigest is for people: it checks for common problems, explains
them, and writes a summary you can review before sharing.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security problems: [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)

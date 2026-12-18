# Contributing to DxDigest

Thanks for helping. The most useful contributions are:

1. **Reports DxDigest misreads.** Open an issue with the `--json` output,
   which already leaves out the machine name and Machine Id, and what you
   expected.
2. **Problems it should spot**, with a DxDiag line that shows them and a
   source that explains what they mean.
3. **Clearer explanations** of live dump codes.

## Set up

```bash
git clone https://github.com/LathanTweaks/dxdigest
cd dxdigest
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e . pytest ruff mypy
```

## Before you open a pull request

```bash
ruff check .
ruff format --check .
mypy
mypy --platform win32
pytest
```

All of these run in CI, with the tests on Linux and Windows. On
Windows, one test runs the real DxDiag.

## Guidelines

- Write findings in plain English for someone who is not an IT professional.
  Say what DxDiag shows; never claim a cause the report cannot support.
- New checks get an id in `CHECKS` in `src/dxdigest/checks.py` and a section in
  `docs/checks.md` (a test checks they match), with tests.
- Live dump code names must come from Microsoft's Kernel Live Dump Code
  Reference.
- Test reports in `tests/fixtures/` are made up by `tests/fixtures/generate.py`.
  Change the script, run it from the repository root, and commit both. A test
  checks that they match. Never commit raw DxDiag reports from real PCs. For
  issue reports, review `--share --json` output and share only relevant lines.
- If you change the output, update the example in `README.md` (a test checks it).

## Releases

Maintainers bump `__version__` in `src/dxdigest/__init__.py`, move the
changelog entries under the new version, and push a `vX.Y.Z` tag. The release
workflow builds the package and creates the GitHub release.

"""Command line: ``dxdigest [DxDiag.txt]``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from . import __version__, live
from .checks import analyze
from .dxdiag import DxDiagError, decode, parse, read
from .report import to_json, to_markdown, to_text

FAIL_ON = {"warn": {"warn", "fail"}, "fail": {"fail"}, "never": set()}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dxdigest",
        description="Turn a DxDiag report into a short summary with the problems first. "
        "The machine name and Machine Id are left out, so the result is safe to post.",
        epilog="With no file on Windows, DxDigest runs DxDiag itself (this takes up to a minute).",
    )
    p.add_argument("file", nargs="?", help="DxDiag text report, or - for standard input")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="print JSON")
    fmt.add_argument("--markdown", action="store_true", help="print Markdown for forums, Reddit or Discord")
    p.add_argument("--problems-only", action="store_true", help="leave out the checks that passed")
    p.add_argument(
        "--fail-on",
        choices=sorted(FAIL_ON),
        default="never",
        help="exit with status 1 when the verdict is at least this bad (default: never)",
    )
    p.add_argument("--version", action="version", version=f"dxdigest {__version__}")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.file == "-":
            report = parse(decode(sys.stdin.buffer.read()))
        elif args.file:
            report = read(args.file)
        else:
            report = parse(live.run())
    except (OSError, DxDiagError) as exc:
        print(f"dxdigest: {exc}", file=sys.stderr)
        return 2
    result = analyze(report)
    show_ok = not args.problems_only
    if args.json:
        output = to_json(result) + "\n"
    elif args.markdown:
        output = to_markdown(result, show_ok=show_ok)
    else:
        output = to_text(result, show_ok=show_ok)
    sys.stdout.write(output)
    return 1 if result.verdict in FAIL_ON[args.fail_on] else 0

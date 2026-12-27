from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from clarifolio.compiler import assert_printable, compile_protocol
from clarifolio.errors import ClarifolioError
from clarifolio.formatter import render_json, render_terminal
from clarifolio.models import SUPPORTED_LOCALES
from clarifolio.schema import load_glossary, load_protocol


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clarifolio")
    subparsers = parser.add_subparsers(dest="command", required=True)
    compile_cmd = subparsers.add_parser("compile")
    compile_cmd.add_argument("protocol_path")
    compile_cmd.add_argument("--locale", choices=SUPPORTED_LOCALES, default="en")
    compile_cmd.add_argument("--json", action="store_true", dest="as_json")
    compile_cmd.add_argument("--release", action="store_true")
    compile_cmd.add_argument("--require-print", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        glossary = load_glossary()
        doc = load_protocol(args.protocol_path, glossary=glossary)
        compiled = compile_protocol(
            doc,
            glossary,
            locale=args.locale,
            release=args.release,
        )
        if args.require_print:
            assert_printable(compiled)
    except ClarifolioError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    output = render_json(compiled) if args.as_json else render_terminal(compiled)
    sys.stdout.write(output)
    return 0

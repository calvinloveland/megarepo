"""Command line interface for slop."""

from __future__ import annotations

import argparse
import sys

from slop import commands
from slop.model import SlopError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="slop",
        description="Descriptions are the source; code is a derivation.",
    )
    parser.add_argument(
        "--store",
        default=str(commands.DEFAULT_STORE),
        help="derivation store directory (default: .slop/store)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="validate structure, canonical form, and store agreement")
    check.add_argument("paths", nargs="*", help="files or directories (default: .)")
    check.add_argument("--strict", action="store_true", help="treat warnings as errors")

    seal = sub.add_parser("seal", help="record the derivation of every description")
    seal.add_argument("paths", nargs="*")

    fmt = sub.add_parser("fmt", help="rewrite documents in canonical form")
    fmt.add_argument("paths", nargs="*")
    fmt.add_argument("--check", action="store_true", help="report instead of rewriting")

    strip = sub.add_parser("strip", help="write description-only skeletons")
    strip.add_argument("paths", nargs="*")

    rebuild = sub.add_parser("rebuild", help="regenerate code from descriptions and store")
    rebuild.add_argument("paths", nargs="*")

    tree = sub.add_parser("tree", help="print the description tree with digests")
    tree.add_argument("paths", nargs="*")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return commands.check(args.paths, args.store, args.strict)
        if args.command == "seal":
            return commands.seal(args.paths, args.store)
        if args.command == "fmt":
            return commands.fmt(args.paths, args.check)
        if args.command == "strip":
            return commands.strip(args.paths, args.store)
        if args.command == "rebuild":
            return commands.rebuild(args.paths, args.store)
        if args.command == "tree":
            return commands.tree(args.paths, args.store)
    except SlopError as error:
        print(f"slop: {error}", file=sys.stderr)
        return 2
    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())

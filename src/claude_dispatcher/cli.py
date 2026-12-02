"""Командний рядок cdp."""

from __future__ import annotations

import argparse
import sys

COMMANDS = {
    "list": "список проєктів",
    "start": "запустити проєкт без опитувальника",
    "sessions": "живі сесії Claude",
    "open": "відкрити фонову сесію у вкладці Warp",
    "status": "квитки запуску за сьогодні",
    "dispatcher": "запустити диспетчер (сервер Remote Control)",
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cdp", description="Диспетчер сесій Claude Code для macOS і Warp.")
    sub = p.add_subparsers(dest="command", metavar="команда")
    for name, help_ in COMMANDS.items():
        sub.add_parser(name, help=help_)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command is None:
        print("ще не реалізовано", file=sys.stderr)
        return 2
    print(f"{args.command}: ще не реалізовано", file=sys.stderr)
    return 2

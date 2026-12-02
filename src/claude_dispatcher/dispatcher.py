"""`cdp dispatcher`: тека-хаб і сервер Remote Control без сесії в простої."""

from __future__ import annotations

import os
import shlex
import sys
from importlib import resources
from pathlib import Path
from typing import NoReturn

from .paths import config_dir

SERVER_NAME = "Диспетчер"


def hub_dir() -> Path:
    return config_dir() / "hub"


def _template(name: str) -> str:
    return resources.files("claude_dispatcher").joinpath("hub", name).read_text(encoding="utf-8")


def ensure_hub(force: bool = False) -> Path:
    """Створює теку-хаб. CLAUDE.md і settings.json не перезаписує без force; обгортку ./cdp оновлює завжди."""
    hub = hub_dir()
    (hub / ".claude").mkdir(parents=True, exist_ok=True)
    for src, dst in (("CLAUDE.md", hub / "CLAUDE.md"), ("settings.json", hub / ".claude" / "settings.json")):
        if force or not dst.exists():
            dst.write_text(_template(src), encoding="utf-8")
    wrapper = hub / "cdp"
    wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -m claude_dispatcher "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    return hub


def run() -> NoReturn:
    import shutil

    if shutil.which("claude") is None:
        print("cdp: команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH.", file=sys.stderr)
        raise SystemExit(127)
    hub = ensure_hub()
    print(f"✔ Тека диспетчера: {hub}")
    print(f"✔ Remote Control: сервер «{SERVER_NAME}» — у простої без сесії Claude (≈150 МБ)")
    print("ℹ Мак не має засинати, поки тебе немає. Кришка закрита = сон.")
    print("── далі працює claude remote-control · Ctrl+C — зупинити ──", flush=True)
    os.chdir(hub)
    argv = ["claude", "remote-control", "--name", SERVER_NAME, "--no-create-session-in-dir"]
    os.execvp(argv[0], argv)

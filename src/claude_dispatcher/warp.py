"""Відкриття нової вкладки Warp з командою через Tab Config і `warp://tab_config/<імʼя>`."""

from __future__ import annotations

import os
import secrets
import shlex
import subprocess
import time
from pathlib import Path

import tomlkit

from .i18n import _

STALE_SECONDS = 120

# Після команди: якщо Claude завершився штатно (/exit — 0, Ctrl+C — 130, `cdp stop` — 143),
# оболонка виходить і Warp закриває вкладку. Інший код (помилка запуску) — вкладка лишається з повідомленням.
CLOSE_ON_EXIT = "; case $? in 0|130|143) exit;; esac"


def tab_config_dir() -> Path:
    return Path(os.environ.get("CDP_WARP_TAB_DIR") or os.path.expanduser("~/.warp/tab_configs"))


def _cleanup_stale(d: Path) -> None:
    now = time.time()
    for f in d.glob("cdp-*.toml"):
        try:
            if now - f.stat().st_mtime > STALE_SECONDS:
                f.unlink()
        except OSError:
            pass


def open_tab(cwd: Path, argv: list[str], title: str) -> Path:
    """Відкриває вкладку Warp у теці `cwd`, яка одразу виконує `argv`. Повертає шлях до конфігу."""
    d = tab_config_dir()
    d.mkdir(parents=True, exist_ok=True)
    _cleanup_stale(d)
    name = f"cdp-{secrets.token_hex(4)}"
    doc = tomlkit.document()
    doc.add(tomlkit.comment(_("Тимчасовий конфіг cdp, видаляється автоматично.")))
    doc["name"] = name
    doc["title"] = title
    pane = tomlkit.table()
    pane["id"] = "main"
    pane["type"] = "terminal"
    pane["directory"] = str(cwd)
    pane["commands"] = [shlex.join(argv) + CLOSE_ON_EXIT]
    panes = tomlkit.aot()
    panes.append(pane)
    doc["panes"] = panes
    f = d / f"{name}.toml"
    f.write_text(tomlkit.dumps(doc), encoding="utf-8")
    subprocess.run(["open", f"warp://tab_config/{name}"], check=True)
    return f

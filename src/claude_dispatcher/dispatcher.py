"""`cdp dispatcher`: тека-хаб і сервер Remote Control без сесії в простої."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
from importlib import resources
from pathlib import Path
from typing import NoReturn

from .paths import config_dir

from .sessions import DISPATCHER_NAME as SERVER_NAME


def hub_dir() -> Path:
    return config_dir() / "hub"


def _template(name: str) -> str:
    return resources.files("claude_dispatcher").joinpath("hub", name).read_text(encoding="utf-8")


def _state_file(hub: Path) -> Path:
    return hub / ".cdp-templates.json"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _remember(hub: Path, name: str, text: str) -> None:
    """Запамʼятовує, що файл `name` записав сам cdp (щоб потім оновлювати лише незмінені)."""
    f = _state_file(hub)
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[name] = _hash(text)
    f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


# Хеші шаблонів попередніх версій: такі файли теж вважаються незміненими й оновлюються.
SHIPPED = {
    "CLAUDE.md": {"f5098d45d13b283b5230200bd9641079c58c7f1996a4258093ae3ce63d3fb18b"},  # 0.1.0
    "settings.json": {"fa92324a1ced60e29718c971e8f6f1aa84d04da88b1ee54a73eda423deca6fb2"},  # 0.1.0
}


def _written_by_cdp(hub: Path, name: str, current: str) -> bool:
    if _hash(current) in SHIPPED.get(name, set()):
        return True
    try:
        data = json.loads(_state_file(hub).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return data.get(name) == _hash(current)


def ensure_hub(force: bool = False) -> Path:
    """Створює або оновлює теку-хаб.

    CLAUDE.md і settings.json оновлюються до нового шаблону, лише якщо користувач їх не змінював
    (або з force). Обгортка ./cdp оновлюється завжди.
    """
    hub = hub_dir()
    (hub / ".claude").mkdir(parents=True, exist_ok=True)
    for src, dst in (("CLAUDE.md", hub / "CLAUDE.md"), ("settings.json", hub / ".claude" / "settings.json")):
        new = _template(src)
        if dst.exists() and not force:
            current = dst.read_text(encoding="utf-8")
            if current == new or not _written_by_cdp(hub, src, current):
                continue
        dst.write_text(new, encoding="utf-8")
        _remember(hub, src, new)
    wrapper = hub / "cdp"
    wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -m claude_dispatcher "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    return hub


PHONE_CHEATSHEET = """
З телефона: застосунок Claude → «Код» → сесія «Диспетчер…» (вона завжди в списку).
  Напиши будь-що (або просто відкрий, якщо кнопки вже чекають) → тисни проєкт → «Нова» чи «Продовжити».
  Можна й текстом: «shop-api», «3 продовж», «що працює», «відкрий shop-api», «запуски».
"""


def run(light: bool = False) -> NoReturn:
    """light=False — одна постійна сесія-диспетчер (≈450 МБ разом із сервером);
    light=True — лише сервер без сесії в простої (≈150 МБ), сесію відкриваєш сам: Devices → New session."""
    import shutil

    if shutil.which("claude") is None:
        print("cdp: команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH.", file=sys.stderr)
        raise SystemExit(127)
    hub = ensure_hub()
    print(f"✔ Тека диспетчера: {hub}")
    if light:
        print(f"✔ Remote Control: сервер «{SERVER_NAME}» без сесії в простої (≈150 МБ). На телефоні: Devices → New session")
    else:
        print(f"✔ Remote Control: сервер «{SERVER_NAME}» з однією постійною сесією-диспетчером (≈450 МБ)")
    print("ℹ Мак не має засинати, поки тебе немає. Кришка закрита = сон.")
    print(PHONE_CHEATSHEET)
    print("── далі працює claude remote-control · Ctrl+C — зупинити ──", flush=True)
    os.chdir(hub)
    argv = ["claude", "remote-control", "--name", SERVER_NAME]
    argv += ["--no-create-session-in-dir"] if light else ["--remote-control-session-name-prefix", SERVER_NAME]
    os.execvp(argv[0], argv)

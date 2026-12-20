"""`cdp dispatcher`: тека-хаб і сервер Remote Control без сесії в простої."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import sys
from importlib import resources
from pathlib import Path
from typing import NoReturn

from .i18n import N_, _, lang
from .paths import config_dir
from .sessions import dispatcher_name


def hub_dir() -> Path:
    return config_dir() / "hub"


def _template(name: str) -> str:
    return resources.files("claude_dispatcher").joinpath("hub", name).read_text(encoding="utf-8")


def _template_for(name: str) -> str:
    """Шаблон мовою інтерфейсу: для англійської CLAUDE.md береться з CLAUDE.en.md (settings.json спільний)."""
    if name == "CLAUDE.md" and lang() == "en":
        return _template("CLAUDE.en.md")
    return _template(name)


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
    (або з force). Обгортка ./cdp оновлюється завжди. CLAUDE.md — мовою інтерфейсу (CLAUDE.en.md для англійської).
    """
    hub = hub_dir()
    (hub / ".claude").mkdir(parents=True, exist_ok=True)
    for src, dst in (("CLAUDE.md", hub / "CLAUDE.md"), ("settings.json", hub / ".claude" / "settings.json")):
        new = _template_for(src)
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


PHONE_CHEATSHEET = N_("""
З телефона: застосунок Claude → «Код» → сесія «Диспетчер…» (вона завжди в списку).
  Напиши будь-що (або просто відкрий, якщо кнопки вже чекають) → тисни проєкт → «Нова» чи «Продовжити».
  Можна й текстом: «shop-api», «3 продовж», «що працює», «відкрий shop-api», «закрий shop-api», «процеси», «запуски».
  Закінчив у проєкті — напиши там /exit: Claude завершиться, вкладка на Маці закриється.
""")


def _server_argv(light: bool) -> list[str]:
    name = dispatcher_name()
    argv = ["claude", "remote-control", "--name", name]
    argv += ["--no-create-session-in-dir"] if light else ["--remote-control-session-name-prefix", name]
    return argv


class Server:
    """Сервер Remote Control у фоні цієї вкладки: власний псевдотермінал (без TTY він завершується)."""

    def __init__(self, hub: Path, light: bool):
        import pty
        import threading
        from collections import deque

        master, slave = pty.openpty()
        self.proc = subprocess.Popen(_server_argv(light), cwd=hub, stdin=slave, stdout=slave, stderr=slave,
                                     start_new_session=True, close_fds=True)
        os.close(slave)
        self.master = master
        self.tail: deque[str] = deque(maxlen=200)
        self.env_url: str | None = None
        threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self) -> None:
        """Читає вивід сервера, щоб буфер псевдотермінала не заповнився; запамʼятовує посилання на середовище."""
        import re

        while True:
            try:
                chunk = os.read(self.master, 4096)
            except OSError:
                return
            if not chunk:
                return
            text = chunk.decode("utf-8", "replace")
            self.tail.append(text)
            m = re.search(r"https://claude\.ai/code\?environment=[\w-]+", text)
            if m:
                self.env_url = m.group(0)

    def alive(self) -> bool:
        return self.proc.poll() is None

    def stop(self) -> None:
        if self.alive():
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        try:
            os.close(self.master)
        except OSError:
            pass


def _launch_from_menu(req) -> str:
    from dataclasses import replace

    from . import config, launch, registry

    project = next((p for p in registry.load(use_cache=False) if p.path == req.project_path), None)
    if project is None:
        return "✖ " + _("Проєкт зник із каталогу")
    t = launch.start(project, replace(req.answers, where="tab"), permission_mode=config.load().permission_mode)
    return {"started": "✔ " + _("{name}: відкрито нову вкладку Warp", name=project.name),
            "in-background": "◐ " + _("{name}: вкладка не відкрилась, запущено у фоні ({id})",
                                      name=project.name, id=t.bg_session_id),
            }.get(t.status, f"✖ {project.name}: {t.error}")


def _check_claude() -> None:
    import shutil

    if shutil.which("claude") is None:
        print("cdp: " + _("команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH."), file=sys.stderr)
        raise SystemExit(127)


def run(light: bool = False, menu: bool = True):
    """Диспетчер.

    menu=True (за замовчуванням): сервер працює у фоні цієї вкладки, а на екрані — меню cdp;
    запуск із меню — лише в нову вкладку. Вихід із меню зупиняє сервер.
    menu=False: вкладка повністю віддається серверу (exec), як до версії 0.4.0.
    light=True — без постійної сесії-диспетчера, лише сервер (≈150 МБ).
    """
    _check_claude()
    hub = ensure_hub()
    if not menu:
        _exec_server(hub, light)

    import signal

    server = Server(hub, light)

    def _bye(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGHUP, _bye)
    signal.signal(signal.SIGTERM, _bye)
    try:
        while True:
            _draw_status(server, light)
            key = _read_key(timeout=5)
            if key is None:
                continue
            if key in MENU_KEYS:
                old = signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C у меню не має зупиняти диспетчер
                try:
                    rc = subprocess.call([sys.executable, "-m", "claude_dispatcher", "_menu"])
                finally:
                    signal.signal(signal.SIGINT, old)
                if rc == 3:
                    break
            elif key in QUIT_KEYS:
                print("\n" + _("Зупинити диспетчер? Телефон більше не зможе запускати проєкти. [y/n] "), end="", flush=True)
                if _read_key(timeout=None) in YES_KEYS:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        print("\n" + _("Диспетчер зупинено."))
    return 0


MENU_KEYS = ("m", "M", "ь", "Ь", "\r", "\n")
QUIT_KEYS = ("q", "Q", "й", "Й")
YES_KEYS = ("y", "Y", "н", "Н")


def _read_key(timeout: float | None) -> str | None:
    """Одна клавіша без Enter; None, якщо за timeout нічого не натиснули."""
    import select
    import termios
    import time
    import tty

    if not sys.stdin.isatty():
        time.sleep(timeout or 1)
        return None
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        r, _, _ = select.select([fd], [], [], timeout)
        return os.read(fd, 4).decode("utf-8", "ignore")[:1] if r else None
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _tree_mb(pid: int) -> float:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout
    kids: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in out.splitlines():
        p, pp, r = (int(x) for x in line.split())
        kids.setdefault(pp, []).append(p)
        rss[p] = r
    total, stack = 0, [pid]
    while stack:
        p = stack.pop()
        total += rss.get(p, 0)
        stack.extend(kids.get(p, []))
    return total / 1024


BOLD, RESET = "\x1b[1m", "\x1b[0m"


def _draw_status(server: "Server", light: bool) -> None:
    alive = server.alive()
    lines = ["\x1b[2J\x1b[H", "\x1b[1;30;48;2;217;119;87m cdp \x1b[0m  " + BOLD + _("Диспетчер") + RESET, ""]
    if alive:
        mode = _("лише сервер (--light)") if light else _("сервер + постійна сесія-диспетчер")
        lines.append("\x1b[32m●\x1b[0m " + _("працює · {mode} · ≈{mb:.0f} МБ", mode=mode, mb=_tree_mb(server.proc.pid)))
    else:
        lines.append("\x1b[31m✖ " + _("сервер зупинився") + "\x1b[0m — " + _("натисни q і запусти cdp dispatcher знову"))
    if server.env_url:
        lines.append("  " + _("посилання для телефона: {url}", url=server.env_url))
    lines += [_(PHONE_CHEATSHEET).rstrip(), "",
              "\x1b[1;30;47m m \x1b[0m " + _("меню cdp (відкривається й закривається, памʼять не тримає)") + "    "
              "\x1b[1;30;47m q \x1b[0m " + _("зупинити диспетчер")]
    print("\n".join(lines), flush=True)


def _exec_server(hub: Path, light: bool) -> NoReturn:
    """Старий режим: вкладка повністю віддається серверу Remote Control."""
    print("✔ " + _("Тека диспетчера: {hub}", hub=hub))
    if light:
        print("✔ " + _("Remote Control: сервер «{name}» без сесії в простої (≈150 МБ). На телефоні: Devices → New session",
                       name=dispatcher_name()))
    else:
        print("✔ " + _("Remote Control: сервер «{name}» з однією постійною сесією-диспетчером (≈450 МБ)",
                       name=dispatcher_name()))
    print("ℹ " + _("Мак не має засинати, поки тебе немає. Кришка закрита = сон."))
    print(_(PHONE_CHEATSHEET))
    print("── " + _("далі працює claude remote-control · Ctrl+C — зупинити") + " ──", flush=True)
    os.chdir(hub)
    argv = _server_argv(light)
    os.execvp(argv[0], argv)

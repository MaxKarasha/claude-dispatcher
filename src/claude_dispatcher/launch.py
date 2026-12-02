"""Стратегії запуску сесії Claude: тут, у новій вкладці Warp, у фоні."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

from . import tickets, warp
from .config import Answers
from .registry import Project
from .tickets import Ticket

TAB_TIMEOUT = 15.0
BG_TIMEOUT = 60.0


def claude_args(t: Ticket, background: bool = False) -> list[str]:
    argv = ["claude", "--bg"] if background else ["claude"]
    argv += ["-n", t.name]
    if t.remote_control:
        argv += ["--remote-control", t.name]
    if t.session == "continue":
        argv.append("-c")
    if t.permission_mode:
        argv += ["--permission-mode", t.permission_mode]
    return argv


def _ticket(project: Project, answers: Answers, where: str, permission_mode: str | None) -> Ticket:
    return tickets.create(
        project=str(project.path),
        name=project.name,
        session=answers.session,
        remote_control=answers.remote_control,
        where=where,
        permission_mode=project.permission_mode or permission_mode,
    )


def _run_command(tid: str) -> list[str]:
    return [sys.executable, "-m", "claude_dispatcher", "_run", tid]


def _explain(output: str) -> str:
    if "not trusted" in output:
        return "Тека ще не довірена для Claude. Запусти `claude` у ній один раз і прийми запит на довіру."
    line = next((l for l in output.strip().splitlines() if l.strip()), "")
    return line or "claude --bg завершився з помилкою"


def start_background(t: Ticket) -> Ticket:
    try:
        r = subprocess.run(claude_args(t, background=True), cwd=Path(t.project),
                           capture_output=True, text=True, timeout=BG_TIMEOUT)
    except FileNotFoundError:
        return tickets.update(t.id, status="failed", where="background", error="Команду claude не знайдено в PATH")
    except subprocess.TimeoutExpired:
        return tickets.update(t.id, status="failed", where="background", error="claude --bg не відповів вчасно")
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"backgrounded\s*·\s*([0-9a-f]{6,})", out)
    if r.returncode == 0 and m:
        return tickets.update(t.id, status="in-background", where="background", bg_session_id=m.group(1), error=None)
    return tickets.update(t.id, status="failed", where="background", error=_explain(out))


def start(project: Project, answers: Answers, *, permission_mode: str | None = None, wait: bool = True) -> Ticket:
    """Запуск у новій вкладці Warp; якщо вкладка не підтвердила старт — у фоні."""
    if not project.path.is_dir():
        t = _ticket(project, answers, "tab", permission_mode)
        return tickets.update(t.id, status="failed", error=f"Теки немає: {project.path}")
    t = _ticket(project, answers, "tab", permission_mode)
    cfg, opened = None, False
    try:
        cfg = warp.open_tab(project.path, _run_command(t.id), title=project.name)
        opened = True
    except (OSError, subprocess.CalledProcessError):
        pass
    if not wait:
        return t
    if opened:
        t = tickets.wait_for(t.id, {"started"}, timeout=TAB_TIMEOUT)
    if isinstance(cfg, Path):
        cfg.unlink(missing_ok=True)
    if t.status == "started":
        return t
    return start_background(tickets.update(t.id, status="created", error=None))


def exec_here(project: Project, answers: Answers, *, permission_mode: str | None = None) -> NoReturn:
    t = _ticket(project, answers, "here", permission_mode)
    tickets.update(t.id, status="started")
    os.chdir(project.path)
    argv = claude_args(t)
    os.execvp(argv[0], argv)


def run_ticket(tid: str) -> NoReturn:
    """Виконується в новій вкладці Warp: позначає квиток started і стає сесією Claude."""
    t = tickets.get(tid)
    if t.status != "created":
        print("cdp: цей запуск уже оброблено (можливо, сесію запущено у фоні).", file=sys.stderr)
        raise SystemExit(1)
    if not Path(t.project).is_dir():
        tickets.update(tid, status="failed", error=f"Теки немає: {t.project}")
        print(f"cdp: теки немає: {t.project}", file=sys.stderr)
        raise SystemExit(1)
    tickets.update(tid, status="started")
    os.chdir(Path(t.project))
    argv = claude_args(t)
    os.execvp(argv[0], argv)

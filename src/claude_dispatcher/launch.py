"""Стратегії запуску сесії Claude: тут, у новій вкладці Warp, у фоні."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

from . import tickets, warp
from .config import Answers
from .history import norm
from .i18n import N_, _
from .paths import claude_json
from .registry import Project
from .tickets import Ticket

TAB_TIMEOUT = 15.0
CLAIM_GRACE = 2.0
BG_TIMEOUT = 60.0
UNTRUSTED = N_("Тека ще не довірена для Claude. Запусти `claude` у ній один раз за Маком і прийми запит на довіру.")
NO_CLAUDE = N_("Команду claude не знайдено в PATH — встанови Claude Code або додай його в PATH.")


def is_trusted(path: Path) -> bool:
    """Чи прийняв користувач довіру до теки (або до батьківської) у ~/.claude.json. Невідомо — True."""
    try:
        data = json.loads(claude_json().read_text(encoding="utf-8"))
        projects = data["projects"]
    except (OSError, ValueError, KeyError, TypeError):
        return True
    if not isinstance(projects, dict):
        return True
    p = norm(path)
    for cand in [p, *p.parents]:
        v = projects.get(str(cand))
        if isinstance(v, dict) and v.get("hasTrustDialogAccepted") is True:
            return True
    return False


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
        return _(UNTRUSTED)
    line = next((l for l in output.strip().splitlines() if l.strip()), "")
    return line or _("claude --bg завершився з помилкою")


def start_background(t: Ticket) -> Ticket:
    try:
        r = subprocess.run(claude_args(t, background=True), cwd=Path(t.project),
                           capture_output=True, text=True, timeout=BG_TIMEOUT)
    except FileNotFoundError:
        return tickets.update(t.id, status="failed", where="background", error=_(NO_CLAUDE))
    except subprocess.TimeoutExpired:
        return tickets.update(t.id, status="failed", where="background", error=_("claude --bg не відповів вчасно"))
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"backgrounded\s*·\s*([0-9a-f]{6,})", out)
    if r.returncode == 0 and m:
        return tickets.update(t.id, status="in-background", where="background", bg_session_id=m.group(1), error=None)
    return tickets.update(t.id, status="failed", where="background", error=_explain(out))


def start(project: Project, answers: Answers, *, permission_mode: str | None = None) -> Ticket:
    """Запуск у новій вкладці Warp; якщо вкладка не підтвердила старт — у фоні.

    Вкладка й запасний шлях змагаються за квиток через tickets.claim(): сесію запускає
    лише переможець, тож пізня вкладка не створить другу сесію.
    """
    t = _ticket(project, answers, "tab", permission_mode)
    if not project.path.is_dir():
        return tickets.update(t.id, status="failed", error=_("Теки немає: {path}", path=project.path))
    if t.origin == "dispatcher" and not is_trusted(project.path):
        return tickets.update(t.id, status="failed", error=_(UNTRUSTED))
    cfg, opened = None, False
    try:
        cfg = warp.open_tab(project.path, _run_command(t.id), title=project.name)
        opened = True
    except (OSError, subprocess.CalledProcessError):
        pass
    if opened:
        t = tickets.wait_for(t.id, {"started"}, timeout=TAB_TIMEOUT, mark_failed=False)
    try:
        if t.status == "started":
            return t
        if tickets.claim(t.id):
            return start_background(t)
        # вкладка вже забрала квиток — дочекаємося, поки вона запише started
        return tickets.wait_for(t.id, {"started", "failed"}, timeout=CLAIM_GRACE, mark_failed=False)
    finally:
        if isinstance(cfg, Path):
            cfg.unlink(missing_ok=True)


def _exec(ticket: Ticket) -> NoReturn:
    os.chdir(Path(ticket.project))
    argv = claude_args(ticket)
    try:
        os.execvp(argv[0], argv)
    except OSError as e:
        tickets.update(ticket.id, status="failed", error=_("Не вдалося запустити claude: {error}", error=e))
        print("cdp: " + _("не вдалося запустити claude: {error}", error=e), file=sys.stderr)
        raise SystemExit(127)
    raise SystemExit(0)  # лише якщо execvp підмінено в тестах


def exec_here(project: Project, answers: Answers, *, permission_mode: str | None = None) -> NoReturn:
    t = _ticket(project, answers, "here", permission_mode)
    tickets.claim(t.id)
    if shutil.which("claude") is None:
        tickets.update(t.id, status="failed", error=_(NO_CLAUDE))
        print(f"cdp: {_(NO_CLAUDE)}", file=sys.stderr)
        raise SystemExit(127)
    _exec(tickets.update(t.id, status="started"))


def run_ticket(tid: str) -> NoReturn:
    """Виконується в новій вкладці Warp: забирає квиток, позначає started і стає сесією Claude."""
    try:
        t = tickets.get(tid)
    except (OSError, ValueError, TypeError):
        print("cdp: " + _("квиток запуску не знайдено — можливо, його вже прибрано."), file=sys.stderr)
        raise SystemExit(1)
    if not tickets.claim(tid):
        print("cdp: " + _("цей запуск уже оброблено (можливо, сесію запущено у фоні)."), file=sys.stderr)
        raise SystemExit(1)
    if shutil.which("claude") is None:
        tickets.update(tid, status="failed", error=_(NO_CLAUDE))
        print(f"cdp: {_(NO_CLAUDE)}", file=sys.stderr)
        raise SystemExit(127)
    if not Path(t.project).is_dir():
        tickets.update(tid, status="failed", error=_("Теки немає: {path}", path=t.project))
        print("cdp: " + _("теки немає: {path}", path=t.project), file=sys.stderr)
        raise SystemExit(1)
    _exec(tickets.update(tid, status="started"))

"""Живі сесії Claude на цьому Маці: `claude agents --json` + памʼять із `ps` + проєкт і квитки."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import tickets, warp
from .history import norm
from .i18n import _, lang


class SessionsUnavailable(Exception):
    pass


@dataclass
class LiveSession:
    pid: int
    short_id: str
    session_id: str
    name: str
    cwd: Path
    kind: str
    status: str
    started_at: datetime
    rss_mb: float | None
    project: str | None
    from_phone: bool
    protected: str | None = None  # чому цю сесію не можна закрити звідси (None — можна)


def _agents() -> list[dict]:
    try:
        r = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        raise SessionsUnavailable(_("Команду claude не знайдено в PATH — без неї список сесій недоступний."))
    except subprocess.TimeoutExpired:
        raise SessionsUnavailable(_("claude agents --json не відповів за 15 с."))
    if r.returncode != 0:
        raise SessionsUnavailable(_("claude agents --json завершився з помилкою: {error}",
                                    error=(r.stderr or r.stdout).strip()[:200]))
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise SessionsUnavailable(_("claude agents --json повернув не JSON — можливо, змінився формат."))
    if not isinstance(data, list):
        raise SessionsUnavailable(_("claude agents --json повернув неочікуваний формат."))
    return [d for d in data if isinstance(d, dict)]


def _rss(pids: list[int]) -> dict[int, float]:
    if not pids:
        return {}
    r = subprocess.run(["ps", "-o", "pid=,rss=", "-p", ",".join(map(str, pids))], capture_output=True, text=True)
    out = {}
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            out[int(parts[0])] = round(int(parts[1]) / 1024, 1)
    return out


def _project_names() -> dict[Path, str]:
    try:
        from . import catalog
        return {e.path: e.name for e in catalog.load()}
    except Exception:
        return {}


def _ancestors() -> set[int]:
    """PID поточного процесу і всіх його предків: сесію, з якої нас викликали, закривати не можна."""
    me = os.getpid()
    try:
        r = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return {me}
    parent = {}
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            parent[int(parts[0])] = int(parts[1])
    out, pid = {me}, me
    while pid in parent and parent[pid] not in out and parent[pid] > 0:
        pid = parent[pid]
        out.add(pid)
    return out


def _hub() -> Path | None:
    try:
        from .dispatcher import hub_dir
        return norm(hub_dir())
    except Exception:
        return None


def list_live() -> list[LiveSession]:
    raw = _agents()
    hub, mine = _hub(), _ancestors()
    rss = _rss([d["pid"] for d in raw if isinstance(d.get("pid"), int)])
    names = _project_names()
    recent = tickets.list_recent(days=7)
    out = []
    for d in raw:
        sid = str(d.get("sessionId", ""))
        short = str(d.get("id") or sid[:8])
        cwd = norm(d.get("cwd", "/"))
        name = str(d.get("name") or short)
        phone = any(
            t.origin == "dispatcher"
            and ((t.bg_session_id and t.bg_session_id == short) or (t.status == "started" and t.name == name and norm(t.project) == cwd))
            for t in recent
        )
        started = d.get("startedAt")
        out.append(LiveSession(
            pid=int(d.get("pid", 0)),
            short_id=short,
            session_id=sid,
            name=name,
            cwd=cwd,
            kind="background" if d.get("kind") == "background" else "interactive",
            status=str(d.get("status", "")),
            started_at=datetime.fromtimestamp(started / 1000) if isinstance(started, (int, float)) else datetime.now(),
            rss_mb=rss.get(int(d.get("pid", 0))),
            project=names.get(cwd),
            from_phone=phone,
            protected=(_("це сесія-диспетчер — її зупиняє `q` у вкладці диспетчера") if hub and cwd == hub
                       else _("це поточна сесія, з якої викликано cdp") if int(d.get("pid", 0)) in mine else None),
        ))
    return sorted(out, key=lambda s: (s.kind != "background", -s.started_at.timestamp()))


def open_in_tab(s: LiveSession) -> None:
    if s.kind != "background":
        raise ValueError(_("Відкрити у вкладці можна лише фонову сесію."))
    warp.open_tab(s.cwd, ["claude", "attach", s.short_id], title=s.project or s.name)
    for t in tickets.list_recent(days=7):
        if t.bg_session_id == s.short_id and t.status == "in-background":
            tickets.update(t.id, status="attached")


def stop(s: LiveSession) -> None:
    """Закриває сесію; розмова зберігається. Фонову — `claude stop`, у вкладці — SIGTERM процесу claude."""
    if s.protected:
        raise ValueError(_("«{name}» не закриваю: {reason}.", name=s.project or s.name, reason=s.protected))
    if s.kind == "background":
        subprocess.run(["claude", "stop", s.short_id], capture_output=True, text=True, timeout=30)
        return
    # PID міг звільнитися й дістатися іншому процесу — перевіряємо, що це досі та сама сесія.
    if not any(d.get("pid") == s.pid and str(d.get("sessionId", "")) == s.session_id for d in _agents()):
        raise LookupError(_("«{name}» уже завершилась.", name=s.project or s.name))
    _terminate(s.pid)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _terminate(pid: int, grace: float = 5.0) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    end = time.time() + grace
    while time.time() < end:
        if not _alive(pid):
            return
        time.sleep(0.1)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def find(query: str) -> LiveSession:
    ss = list_live()
    q = query.strip().lower()
    hits = [s for s in ss if q in (s.short_id.lower(), s.session_id.lower(), s.name.lower(), (s.project or "").lower())]
    if len(hits) != 1:
        hits = [s for s in ss if q in s.name.lower() or q in (s.project or "").lower()] if not hits else hits
    if len(hits) == 1:
        return hits[0]
    raise LookupError(_("Сесію не знайдено") if not hits else
                      _("Кілька сесій підходять: ") + ", ".join(f"{s.name} ({s.short_id})" for s in hits))


def to_json(s: LiveSession) -> dict:
    return {"id": s.short_id, "name": s.name, "path": str(s.cwd), "kind": s.kind, "status": s.status,
            "started_at": s.started_at.isoformat(timespec="seconds"), "rss_mb": s.rss_mb,
            "project": s.project, "from_phone": s.from_phone,
            "closable": s.protected is None, "protected": s.protected}


DISPATCHER_NAME = "Диспетчер"
DISPATCHER_NAMES = {"uk": DISPATCHER_NAME, "en": "Dispatcher"}


def dispatcher_name() -> str:
    """Назва сервера Remote Control (і префікс його сесій у застосунку Claude) мовою інтерфейсу."""
    return DISPATCHER_NAMES.get(lang(), DISPATCHER_NAME)


def dispatcher_running() -> bool:
    """Чи працює сервер `claude remote-control --name Диспетчер` (тобто `cdp dispatcher`) — під будь-якою з назв."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return any("remote-control" in line and any(f"--name {n}" in line for n in DISPATCHER_NAMES.values())
               for line in (r.stdout or "").splitlines())

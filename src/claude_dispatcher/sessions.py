"""Живі сесії Claude на цьому Маці: `claude agents --json` + памʼять із `ps` + проєкт і квитки."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import tickets, warp
from .history import norm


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


def _agents() -> list[dict]:
    try:
        r = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        raise SessionsUnavailable("Команду claude не знайдено в PATH — без неї список сесій недоступний.")
    except subprocess.TimeoutExpired:
        raise SessionsUnavailable("claude agents --json не відповів за 15 с.")
    if r.returncode != 0:
        raise SessionsUnavailable(f"claude agents --json завершився з помилкою: {(r.stderr or r.stdout).strip()[:200]}")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise SessionsUnavailable("claude agents --json повернув не JSON — можливо, змінився формат.")
    if not isinstance(data, list):
        raise SessionsUnavailable("claude agents --json повернув неочікуваний формат.")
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


def list_live() -> list[LiveSession]:
    raw = _agents()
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
        ))
    return sorted(out, key=lambda s: (s.kind != "background", -s.started_at.timestamp()))


def open_in_tab(s: LiveSession) -> None:
    if s.kind != "background":
        raise ValueError("Відкрити у вкладці можна лише фонову сесію.")
    warp.open_tab(s.cwd, ["claude", "attach", s.short_id], title=s.project or s.name)
    for t in tickets.list_recent(days=7):
        if t.bg_session_id == s.short_id and t.status == "in-background":
            tickets.update(t.id, status="attached")


def stop(s: LiveSession) -> None:
    if s.kind != "background":
        raise ValueError("Зупинити можна лише фонову сесію.")
    subprocess.run(["claude", "stop", s.short_id], capture_output=True, text=True, timeout=30)


def find(query: str) -> LiveSession:
    ss = list_live()
    q = query.strip().lower()
    hits = [s for s in ss if q in (s.short_id.lower(), s.session_id.lower(), s.name.lower(), (s.project or "").lower())]
    if len(hits) != 1:
        hits = [s for s in ss if q in s.name.lower() or q in (s.project or "").lower()] if not hits else hits
    if len(hits) == 1:
        return hits[0]
    raise LookupError("Сесію не знайдено" if not hits else "Кілька сесій підходять: " + ", ".join(f"{s.name} ({s.short_id})" for s in hits))


def to_json(s: LiveSession) -> dict:
    return {"id": s.short_id, "name": s.name, "path": str(s.cwd), "kind": s.kind, "status": s.status,
            "started_at": s.started_at.isoformat(timespec="seconds"), "rss_mb": s.rss_mb,
            "project": s.project, "from_phone": s.from_phone}


DISPATCHER_NAME = "Диспетчер"


def dispatcher_running() -> bool:
    """Чи працює сервер `claude remote-control --name Диспетчер` (тобто `cdp dispatcher`)."""
    try:
        r = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return any("remote-control" in line and f"--name {DISPATCHER_NAME}" in line for line in (r.stdout or "").splitlines())

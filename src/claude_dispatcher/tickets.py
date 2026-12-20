"""Квитки запуску: маленький JSON-файл на кожен запуск у `~/.local/state/cdp/tickets/`.

Через квиток вкладка Warp, відкрита «наосліп», отримує параметри, а `cdp start`
дізнається, що сесія справді стартувала.
"""

from __future__ import annotations

import json
import os
import secrets
import tempfile
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from .i18n import _
from .paths import state_dir

STATUSES = ("created", "started", "in-background", "attached", "failed")
FINISHED = {"started", "attached", "failed"}


@dataclass(frozen=True)
class Ticket:
    id: str
    project: str
    name: str
    session: str
    remote_control: bool
    where: str
    permission_mode: str | None
    status: str
    bg_session_id: str | None
    created_at: str
    updated_at: str
    error: str | None
    origin: str = "cdp"


def _dir() -> Path:
    d = state_dir() / "tickets"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _write(t: Ticket) -> Ticket:
    d = _dir()
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".t-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(asdict(t), fh, ensure_ascii=False, indent=1)
    os.replace(tmp, d / f"{t.id}.json")
    return t


def create(*, project: str, name: str, session: str, remote_control: bool, where: str,
           permission_mode: str | None, origin: str | None = None) -> Ticket:
    """origin: звідки запуск — `dispatcher` (змінна CDP_ORIGIN у теці-хабі) або `cdp`."""
    now = datetime.now()
    tid = f"t-{now:%Y%m%d-%H%M}-{secrets.token_hex(2)}"
    ts = _now()
    return _write(Ticket(tid, str(project), name, session, remote_control, where, permission_mode,
                         "created", None, ts, ts, None, origin or os.environ.get("CDP_ORIGIN") or "cdp"))


def get(tid: str) -> Ticket:
    data = json.loads((_dir() / f"{tid}.json").read_text(encoding="utf-8"))
    return Ticket(**data)


def update(tid: str, **fields) -> Ticket:
    if "status" in fields and fields["status"] not in STATUSES:
        raise ValueError(fields["status"])
    return _write(replace(get(tid), **fields, updated_at=_now()))


def claim(tid: str) -> bool:
    """Атомарно «забирає» квиток: True лише для першого, хто спитав (вкладка або запасний шлях)."""
    try:
        fd = os.open(_dir() / f"{tid}.claim", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.close(fd)
    return True


def wait_for(tid: str, statuses: set[str], timeout: float = 15.0, mark_failed: bool = True) -> Ticket:
    """Чекає, поки квиток перейде в один зі станів; інакше (якщо mark_failed) позначає його failed."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        t = get(tid)
        if t.status in statuses or t.status == "failed":
            return t
        time.sleep(0.1)
    t = get(tid)
    if t.status in statuses or not mark_failed:
        return t
    return update(tid, status="failed", error=_("Сесія не підтвердила старт за {timeout:g} с", timeout=timeout))


def list_recent(days: int = 1) -> list[Ticket]:
    since = datetime.now().astimezone() - timedelta(days=days)
    out = []
    for f in _dir().glob("t-*.json"):
        try:
            t = Ticket(**json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            continue
        try:
            recent = datetime.fromisoformat(t.updated_at).astimezone() >= since
        except ValueError:
            continue
        if recent:
            out.append(t)
    return sorted(out, key=lambda t: t.created_at, reverse=True)


def cleanup(days: int = 7) -> int:
    """Видаляє завершені квитки, старші за `days` днів. Фонові не чіпає."""
    since = datetime.now().astimezone() - timedelta(days=days)
    n = 0
    for f in _dir().glob("t-*.json"):
        try:
            t = Ticket(**json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            continue
        try:
            old = datetime.fromisoformat(t.updated_at).astimezone() < since
        except ValueError:
            old = True
        if t.status in FINISHED and old:
            f.unlink(missing_ok=True)
            (f.parent / f"{t.id}.claim").unlink(missing_ok=True)
            n += 1
    return n

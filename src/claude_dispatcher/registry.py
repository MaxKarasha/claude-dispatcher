"""Реєстр: каталог проєктів + git-дані + час останнього використання → картки."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import catalog, gitinfo, history
from .catalog import Entry
from .history import norm
from .i18n import _
from .paths import state_dir

CACHE_TTL = 600  # секунд


class ProjectNotFound(Exception):
    pass


class AmbiguousProject(Exception):
    def __init__(self, query: str, candidates: list["Project"]):
        super().__init__(_("Кілька проєктів підходять під «{query}»", query=query))
        self.candidates = candidates


@dataclass
class Project:
    entry: Entry
    last_used: datetime | None
    repo: str | None
    branch: str | None
    exists: bool

    @property
    def path(self) -> Path:
        return self.entry.path

    @property
    def name(self) -> str:
        return self.entry.name

    @property
    def pinned(self) -> bool:
        return self.entry.pinned

    @property
    def permission_mode(self) -> str | None:
        return self.entry.permission_mode


def _cache_file() -> Path:
    return state_dir() / "registry.json"


def _read_cache() -> dict | None:
    try:
        data = json.loads(_cache_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if time.time() - data.get("built_at", 0) > CACHE_TTL:
        return None
    return data.get("items", {})


def _write_cache(items: dict) -> None:
    f = _cache_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=".registry-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"built_at": time.time(), "items": items}, fh, ensure_ascii=False)
    os.replace(tmp, f)


def _sort_key(p: Project):
    ts = p.last_used.timestamp() if p.last_used else float("-inf")
    return (not p.pinned, -ts, p.name.lower())


def _build(entries: list[Entry], extras: dict) -> list[Project]:
    out = []
    for e in entries:
        x = extras.get(str(e.path), {})
        lu = x.get("last_used")
        out.append(
            Project(
                entry=e,
                last_used=datetime.fromtimestamp(lu) if lu else None,
                repo=x.get("repo"),
                branch=x.get("branch"),
                exists=e.path.is_dir(),
            )
        )
    return out


def refresh() -> list[Project]:
    """Синхронізує каталог з історією, перечитує git-дані й пише кеш. Повертає всі записи."""
    catalog.sync_from_history()
    entries = catalog.load()
    used = history.scan()
    items = {}
    for e in entries:
        repo, branch = gitinfo.read(e.path) if e.path.is_dir() else (None, None)
        lu = used.get(e.path)
        items[str(e.path)] = {"repo": repo, "branch": branch, "last_used": lu.timestamp() if lu else None}
    _write_cache(items)
    return _build(entries, items)


def load(use_cache: bool = True, archived: bool = False) -> list[Project]:
    """Видимі проєкти (або лише архівні), відсортовані для карток."""
    items = _read_cache() if use_cache else None
    if items is None:
        projects = refresh()
    else:
        entries = catalog.load()
        for e in entries:
            if str(e.path) not in items and e.path.is_dir():
                repo, branch = gitinfo.read(e.path)
                items[str(e.path)] = {"repo": repo, "branch": branch, "last_used": None}
        projects = _build(entries, items)
    projects = [p for p in projects if p.entry.archived == archived]
    return sorted(projects, key=_sort_key)


def resolve(query: str, archived: bool = False) -> Project:
    projects = load(archived=archived)
    q = query.strip()
    as_path = norm(q)
    exact = [p for p in projects if p.path == as_path]
    if not exact:
        shown = display_names(projects)
        exact = [p for p in projects if shown[p.path].lower() == q.lower()]
    if not exact:
        exact = [p for p in projects if p.name.lower() == q.lower()]
    if not exact:
        ql = q.lower()
        exact = [p for p in projects if ql in p.name.lower() or ql in str(p.path).lower()]
    if len(exact) == 1:
        return exact[0]
    if not exact:
        raise ProjectNotFound(_("Проєкт «{query}» не знайдено", query=query))
    raise AmbiguousProject(query, exact)


def display_names(projects: list[Project]) -> dict[Path, str]:
    """Назви для показу; однакові назви розрізняються батьківською текою: «docs (work)»."""
    counts: dict[str, int] = {}
    for p in projects:
        counts[p.name.lower()] = counts.get(p.name.lower(), 0) + 1
    return {p.path: (f"{p.name} ({p.path.parent.name})" if counts[p.name.lower()] > 1 else p.name) for p in projects}

"""Каталог проєктів `projects.toml` — єдине джерело списку проєктів cdp.

Синхронізація з історією Claude лише дописує нові теки й ніколи не змінює
наявні записи. Файл пишеться через tomlkit, тож коментарі користувача
зберігаються.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

import tomlkit
import tomlkit.exceptions
import tomlkit.items

from . import history
from .history import norm
from .i18n import N_, _
from .paths import config_dir

HEADER = N_(
    "Каталог проєктів cdp. Редагуй вільно: назва, шлях, pinned, archived,\n"
    "permission_mode, note. Нові теки з історії Claude дописуються в кінець."
)
FIELDS = ("name", "pinned", "archived", "permission_mode", "note")


class CatalogError(Exception):
    """projects.toml не читається — повідомлення для людини, без траси."""


@dataclass
class Entry:
    path: Path
    name: str
    pinned: bool = False
    archived: bool = False
    permission_mode: str | None = None
    note: str | None = None


def catalog_path() -> Path:
    return config_dir() / "projects.toml"


def _display(p: Path) -> str:
    home = str(Path.home())
    s = str(p)
    return "~" + s[len(home):] if s == home or s.startswith(home + "/") else s


def _read_doc() -> tomlkit.TOMLDocument | None:
    f = catalog_path()
    if not f.exists():
        return None
    try:
        return tomlkit.parse(f.read_text(encoding="utf-8"))
    except (tomlkit.exceptions.TOMLKitError, UnicodeDecodeError) as e:
        raise CatalogError(_("{file}: {error}. Виправ файл (cdp edit) і спробуй ще раз.", file=f, error=e)) from e


def _write_doc(doc: tomlkit.TOMLDocument) -> None:
    f = catalog_path()
    f.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=".projects-", suffix=".toml")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(tomlkit.dumps(doc))
    os.replace(tmp, f)


def _projects(doc: tomlkit.TOMLDocument):
    if "project" not in doc:
        doc.append("project", tomlkit.aot())
    if not isinstance(doc["project"], tomlkit.items.AoT):
        raise CatalogError(_("{file}: «project» має бути масивом таблиць [[project]]. Виправ файл (cdp edit).",
                              file=catalog_path()))
    return doc["project"]


def _items(doc) -> list:
    """Записи [[project]]; усе інше під ключем project ігнорується."""
    raw = doc.get("project", [])
    return [t for t in raw if hasattr(t, "get")] if isinstance(raw, list) else []


def _entry(t) -> Entry | None:
    path = t.get("path")
    if not isinstance(path, str) or not path.strip():
        return None
    p = norm(path)
    pm = t.get("permission_mode")
    note = t.get("note")
    return Entry(
        path=p,
        name=str(t.get("name") or p.name),
        pinned=t.get("pinned") is True,
        archived=t.get("archived") is True,
        permission_mode=str(pm) if isinstance(pm, str) and pm and pm != "default" else None,
        note=str(note) if isinstance(note, str) and note else None,
    )


def _new_doc() -> tomlkit.TOMLDocument:
    doc = tomlkit.document()
    for line in _(HEADER).splitlines():
        doc.add(tomlkit.comment(line))
    doc.add(tomlkit.nl())
    return doc


def _append(doc, path: Path, name: str) -> Entry:
    t = tomlkit.table()
    t["name"] = name
    t["path"] = _display(path)
    _projects(doc).append(t)
    return Entry(path=path, name=name)


def load() -> list[Entry]:
    """Усі записи каталогу (разом з архівними). Створює каталог, якщо його немає."""
    doc = _read_doc()
    if doc is None:
        sync_from_history()
        doc = _read_doc() or _new_doc()
    return [e for t in _items(doc) if (e := _entry(t))]


def sync_from_history() -> list[Entry]:
    """Дописує теки з історії Claude, яких ще немає в каталозі. Повертає дописані."""
    doc = _read_doc()
    created = doc is None
    if created:
        doc = _new_doc()
    known = {e.path for t in _items(doc) if (e := _entry(t))}
    known.add(norm(config_dir() / "hub"))  # тека диспетчера — не проєкт
    added = []
    for path in history.scan():
        if path in known or not path.is_dir():
            continue
        added.append(_append(doc, path, path.name))
        known.add(path)
    if added or created:
        _write_doc(doc)
    return added


def add(path: Path, name: str | None = None) -> Entry:
    p = norm(path)
    doc = _read_doc() or _new_doc()
    if any((e := _entry(t)) and e.path == p for t in _items(doc)):
        raise ValueError(_("Проєкт уже є в каталозі: {path}", path=_display(p)))
    e = _append(doc, p, name or p.name)
    _write_doc(doc)
    return e


def update(path: Path, **fields) -> Entry:
    """Змінює поля запису (name, pinned, archived, permission_mode, note)."""
    bad = set(fields) - set(FIELDS)
    if bad:
        raise TypeError(_("Невідомі поля: {fields}", fields=", ".join(sorted(bad))))
    p = norm(path)
    doc = _read_doc()
    if doc is None:
        raise KeyError(_display(p))
    for t in _items(doc):
        e = _entry(t)
        if e and e.path == p:
            for k, v in fields.items():
                if v is None or v is False:
                    if k in t:
                        del t[k]
                else:
                    t[k] = v
            _write_doc(doc)
            return _entry(t)
    raise KeyError(_display(p))

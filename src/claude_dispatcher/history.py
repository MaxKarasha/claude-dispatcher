"""Історія Claude Code: у яких теках і коли востаннє працювали сесії."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path

from .paths import claude_dir, claude_json

MAX_LINES = 50
MAX_BYTES = 256 * 1024


def norm(p: str | Path) -> Path:
    """Абсолютний шлях без `~` і зайвих `..`; симлінки не розкриваються."""
    return Path(os.path.normpath(os.path.expanduser(str(p))))


def _cwd_from(f: Path) -> str | None:
    """Шукає поле cwd у перших рядках jsonl, не читаючи файл цілком."""
    read = 0
    try:
        with f.open("rb") as fh:
            for i, raw in enumerate(fh):
                read += len(raw)
                if i >= MAX_LINES or read > MAX_BYTES:
                    break
                try:
                    obj = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(obj, dict) and isinstance(obj.get("cwd"), str):
                    return obj["cwd"]
    except OSError:
        return None
    return None


def encode(path: Path) -> str:
    """Як Claude Code називає теку історії: усе, крім латиниці й цифр, → «-»."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def _dir_mtime(d: Path) -> datetime | None:
    try:
        times = [d.stat().st_mtime] + [f.stat().st_mtime for f in d.iterdir()]
    except OSError:
        return None
    return datetime.fromtimestamp(max(times))


def _from_jsonl(root: Path) -> dict[Path, datetime]:
    found: dict[Path, datetime] = {}
    for d in root.iterdir():
        if not d.is_dir():
            continue
        files = []
        for f in d.glob("*.jsonl"):
            try:
                files.append((f.stat().st_mtime, f))
            except OSError:
                continue
        for mtime, f in sorted(files, reverse=True):
            cwd = _cwd_from(f)
            if cwd:
                p = norm(cwd)
                t = datetime.fromtimestamp(mtime)
                if p not in found or found[p] < t:
                    found[p] = t
                break
    return found


def _from_claude_json(root: Path) -> dict[Path, datetime | None]:
    """Шляхи з ~/.claude.json (лише ключі projects); час — за текою історії, якщо вона є."""
    try:
        data = json.loads(claude_json().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, dict):
        return {}
    skip = {Path("/"), norm("~")}
    out: dict[Path, datetime | None] = {}
    for key in projects:
        p = norm(key)
        if p in skip:
            continue
        out[p] = _dir_mtime(root / encode(p)) if root.is_dir() else None
    return out


def scan() -> dict[Path, datetime | None]:
    """Тека → час останньої сесії (або None), від найсвіжішої; без часу — в кінці."""
    root = claude_dir() / "projects"
    found: dict[Path, datetime | None] = dict(_from_claude_json(root))
    if root.is_dir():
        for p, t in _from_jsonl(root).items():
            old = found.get(p)
            found[p] = t if old is None or old < t else old
    return dict(sorted(found.items(), key=lambda kv: (kv[1] is None, -(kv[1].timestamp() if kv[1] else 0))))

"""Гілка й репозиторій проєкту — читаємо файли `.git` напряму, без запуску git."""

from __future__ import annotations

import re
from pathlib import Path


def _git_dirs(path: Path) -> tuple[Path, Path] | None:
    """(тека з HEAD, спільна тека з config) або None, якщо git немає."""
    dot = path / ".git"
    if dot.is_dir():
        return dot, dot
    if dot.is_file():
        text = dot.read_text(errors="replace").strip()
        if not text.startswith("gitdir:"):
            return None
        gitdir = Path(text.split(":", 1)[1].strip())
        if not gitdir.is_absolute():
            gitdir = (path / gitdir).resolve()
        common = gitdir
        commondir = gitdir / "commondir"
        if commondir.is_file():
            c = Path(commondir.read_text().strip())
            common = c if c.is_absolute() else (gitdir / c).resolve()
        return gitdir, common
    return None


def _branch(gitdir: Path) -> str | None:
    try:
        head = (gitdir / "HEAD").read_text(errors="replace").strip()
    except OSError:
        return None
    if head.startswith("ref:"):
        ref = head.split(":", 1)[1].strip()
        return ref.removeprefix("refs/heads/")
    return head[:7] or None


def _origin(common: Path) -> str | None:
    try:
        text = (common / "config").read_text(errors="replace")
    except OSError:
        return None
    in_origin = False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("["):
            in_origin = s.replace(" ", "") in ('[remote"origin"]',)
            continue
        if in_origin and s.startswith("url"):
            return s.split("=", 1)[1].strip()
    return None


def normalize_remote(url: str) -> str:
    """git@github.com:a/b.git, https://u@host/a/b.git, ssh://git@host:22/a/b → host/a/b."""
    u = url.strip()
    m = re.match(r"^[\w.+-]+://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+)$", u)
    if m:
        host, rest = m.groups()
    else:
        m = re.match(r"^(?:[^@]+@)?([^:]+):(.+)$", u)
        if not m:
            return u
        host, rest = m.groups()
    rest = rest.rstrip("/").removesuffix(".git")
    return f"{host}/{rest}"


def read(path: Path) -> tuple[str | None, str | None]:
    """(репозиторій, гілка); (None, None), якщо це не git."""
    dirs = _git_dirs(Path(path))
    if dirs is None:
        return None, None
    gitdir, common = dirs
    origin = _origin(common)
    return (normalize_remote(origin) if origin else None), _branch(gitdir)

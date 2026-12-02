"""Де cdp тримає свої файли. Для тестів корені перевизначаються змінними середовища."""

import os
from pathlib import Path


def _dir(env: str, default: str) -> Path:
    return Path(os.environ.get(env) or os.path.expanduser(default))


def config_dir() -> Path:
    return _dir("CDP_CONFIG_DIR", "~/.config/cdp")


def state_dir() -> Path:
    return _dir("CDP_STATE_DIR", "~/.local/state/cdp")


def claude_dir() -> Path:
    return _dir("CDP_CLAUDE_DIR", "~/.claude")


def claude_json() -> Path:
    """Конфіг Claude Code з переліком тек, де його запускали (ключ projects)."""
    return _dir("CDP_CLAUDE_JSON", "~/.claude.json")

"""Поведінка cdp (`config.toml`) і запамʼятовані відповіді опитувальника (`answers.json`)."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

import tomlkit

from .history import norm
from .i18n import _
from .paths import config_dir, state_dir

QUESTIONS = ("session", "remote_control", "where")


class ConfigError(Exception):
    """config.toml не читається — повідомлення для людини, без траси."""


@dataclass(frozen=True)
class Answers:
    session: Literal["new", "continue"] = "new"
    remote_control: bool = True
    where: Literal["here", "tab"] = "here"


@dataclass
class Config:
    ask: list[str] = field(default_factory=lambda: list(QUESTIONS))
    defaults: Answers = field(default_factory=Answers)
    permission_mode: str | None = None


def _answers_from(d: dict, base: Answers) -> Answers:
    session = d.get("session", base.session)
    where = d.get("where", base.where)
    rc = d.get("remote_control", base.remote_control)
    return Answers(
        session=session if session in ("new", "continue") else base.session,
        remote_control=rc if isinstance(rc, bool) else base.remote_control,
        where=where if where in ("here", "tab") else base.where,
    )


def load() -> Config:
    f = config_dir() / "config.toml"
    if not f.exists():
        return Config()
    try:
        doc = tomlkit.parse(f.read_text(encoding="utf-8")).unwrap()
    except Exception as e:
        raise ConfigError(_("{file}: {error}. Виправ файл і спробуй ще раз.", file=f, error=e)) from e
    survey = doc.get("survey") if isinstance(doc.get("survey"), dict) else {}
    defaults = doc.get("defaults") if isinstance(doc.get("defaults"), dict) else {}
    raw_ask = survey.get("ask", list(QUESTIONS))
    ask = [q for q in raw_ask if q in QUESTIONS] if isinstance(raw_ask, list) else list(QUESTIONS)
    pm = defaults.get("permission_mode")
    return Config(
        ask=ask,
        defaults=_answers_from(defaults, Answers()),
        permission_mode=pm if isinstance(pm, str) and pm not in ("", "default") else None,
    )


def ui_lang() -> str | None:
    """`[ui] lang` з config.toml без помилок: файл зламаний чи поля немає — None."""
    try:
        doc = tomlkit.parse((config_dir() / "config.toml").read_text(encoding="utf-8")).unwrap()
    except Exception:
        return None
    ui = doc.get("ui")
    v = ui.get("lang") if isinstance(ui, dict) else None
    return v if isinstance(v, str) else None


def _answers_file() -> Path:
    return state_dir() / "answers.json"


def _read_all() -> dict:
    try:
        data = json.loads(_answers_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_answers(path: Path) -> Answers | None:
    d = _read_all().get(str(norm(path)))
    return _answers_from(d, Answers()) if isinstance(d, dict) else None


def save_answers(path: Path, answers: Answers) -> None:
    data = _read_all()
    data[str(norm(path))] = asdict(answers)
    f = _answers_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=f.parent, prefix=".answers-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, f)

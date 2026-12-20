"""Мова інтерфейсу: українська (вихідні рядки в коді) або англійська (переклади в `i18n_en`).

Порядок вибору: змінна `CDP_LANG` → `[ui] lang` у `~/.config/cdp/config.toml` → автоматично:
`uk`, якщо серед мов macOS (AppleLanguages) є українська або `LC_ALL`/`LC_MESSAGES`/`LANG`
починається з `uk`; інакше `en`.

Рядок у коді лишається українським: `_("Проєкт «{name}» не знайдено", name=q)`. Для англійської
`_()` бере переклад зі словника за цим самим рядком. Таблиці на рівні модуля позначаються `N_()`
і перекладаються вже під час показу.
"""

from __future__ import annotations

import os
import re
import subprocess
from functools import lru_cache

LANGS = ("uk", "en")
_lang: str | None = None


def _norm(value) -> str | None:
    v = str(value or "").strip().lower()
    return v if v in LANGS else None


def parse_apple_languages(text: str) -> list[str]:
    """Вивід `defaults read -g AppleLanguages` («(\\n "en-UA",\\n "uk-UA"\\n)») → ["en-UA", "uk-UA"]."""
    return re.findall(r"[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]+)*", text.replace("(", " ").replace(")", " "))


@lru_cache(maxsize=1)
def apple_languages() -> tuple[str, ...]:
    """Мови macOS у порядку вподобань; будь-яка помилка — порожньо. Читаємо один раз на процес."""
    try:
        r = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ()
    return tuple(parse_apple_languages(r.stdout or "")) if r.returncode == 0 else ()


def _is_uk(code: str) -> bool:
    c = code.strip().lower()
    return c == "uk" or c.startswith(("uk-", "uk_", "uk."))


def _config_lang() -> str | None:
    try:
        from .config import ui_lang
        return ui_lang()
    except Exception:
        return None


def resolve(env=None, config_lang=None, apple=None) -> str:
    """Яку мову взяти. `env` — словник змінних середовища, `config_lang` і `apple` — функції (для тестів)."""
    env = os.environ if env is None else env
    forced = _norm(env.get("CDP_LANG"))
    if forced:
        return forced
    configured = _norm((config_lang or _config_lang)())
    if configured:
        return configured
    if any(_is_uk(env.get(k) or "") for k in ("LC_ALL", "LC_MESSAGES", "LANG")):
        return "uk"
    return "uk" if any(_is_uk(x) for x in (apple or apple_languages)()) else "en"


def lang() -> str:
    global _lang
    if _lang is None:
        _lang = resolve()
    return _lang


def set_lang(code: str | None) -> None:
    """Задати мову явно (None — визначити заново під час наступного виклику)."""
    global _lang
    _lang = _norm(code) if code else None


def _(text: str, **kw) -> str:
    """Переклад рядка (англійський — зі словника, якщо мова `en`) з підстановкою `{name}`."""
    if lang() == "en":
        from .i18n_en import EN
        text = EN.get(text, text)
    return text.format(**kw) if kw else text


def N_(text: str) -> str:
    """Позначка для рядків у таблицях модуля: перекладаються пізніше через `_()`."""
    return text


def plural(n: int, forms: tuple[str, str, str]) -> str:
    """«1 проєкт, 2 проєкти, 5 проєктів»; англійською — «1 project, 2 projects» за словником `PLURALS`."""
    if lang() == "en":
        from .i18n_en import PLURALS
        one, many = PLURALS.get(forms, (forms[0], forms[2]))
        return f"{n} {one if n == 1 else many}"
    if n % 10 == 1 and n % 100 != 11:
        w = forms[0]
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        w = forms[1]
    else:
        w = forms[2]
    return f"{n} {w}"

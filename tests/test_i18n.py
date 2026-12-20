import ast
import json
import re
import string
from pathlib import Path

import pytest

from claude_dispatcher import i18n
from claude_dispatcher.i18n_en import EN, PLURALS

SRC = Path(__file__).resolve().parents[1] / "src" / "claude_dispatcher"
APPLE_UK = '(\n    "en-UA",\n    "uk-UA"\n)\n'


@pytest.fixture
def en(monkeypatch):
    monkeypatch.setenv("CDP_LANG", "en")
    i18n.set_lang(None)


# ---- вибір мови ----

def _resolve(env=None, cfg=None, apple=()):
    return i18n.resolve(env=env or {}, config_lang=lambda: cfg, apple=lambda: apple)


def test_env_wins_over_config_and_system():
    assert _resolve({"CDP_LANG": "en", "LANG": "uk_UA.UTF-8"}, cfg="uk", apple=("uk-UA",)) == "en"
    assert _resolve({"CDP_LANG": "UK"}, cfg="en") == "uk"


def test_config_wins_over_system():
    assert _resolve({"LANG": "uk_UA.UTF-8"}, cfg="en", apple=("uk-UA",)) == "en"
    assert _resolve({}, cfg="uk", apple=("en-US",)) == "uk"


def test_invalid_values_are_ignored():
    assert _resolve({"CDP_LANG": "de"}, cfg="fr", apple=("en-US",)) == "en"
    assert _resolve({"CDP_LANG": ""}, cfg=None, apple=("uk",)) == "uk"


def test_auto_author_machine_is_uk():
    """AppleLanguages ("en-UA", "uk-UA") і LANG=C.UTF-8 — українська."""
    assert _resolve({"LANG": "C.UTF-8"}, apple=tuple(i18n.parse_apple_languages(APPLE_UK))) == "uk"


def test_auto_locale_env():
    assert _resolve({"LC_ALL": "uk_UA.UTF-8"}) == "uk"
    assert _resolve({"LC_MESSAGES": "uk"}) == "uk"
    assert _resolve({"LANG": "en_US.UTF-8"}, apple=("en-US", "de-DE")) == "en"


def test_auto_ukrainian_region_is_not_ukrainian_language():
    assert _resolve({"LANG": "C.UTF-8"}, apple=("en-UA", "ru-UA")) == "en"


def test_parse_apple_languages():
    assert i18n.parse_apple_languages(APPLE_UK) == ["en-UA", "uk-UA"]
    assert i18n.parse_apple_languages('(\n    "zh-Hans-CN",\n    en\n)') == ["zh-Hans-CN", "en"]
    assert i18n.parse_apple_languages("") == []


def test_apple_languages_failure_is_ignored(monkeypatch):
    import subprocess

    def boom(*a, **kw):
        raise FileNotFoundError("defaults")

    i18n.apple_languages.cache_clear()
    monkeypatch.setattr(subprocess, "run", boom)
    try:
        assert i18n.apple_languages() == ()
    finally:
        i18n.apple_languages.cache_clear()


def test_config_ui_lang(tmp_env, monkeypatch):
    monkeypatch.delenv("CDP_LANG")
    (tmp_env["config"] / "config.toml").write_text('[ui]\nlang = "en"\n')
    i18n.set_lang(None)
    assert i18n.lang() == "en"
    (tmp_env["config"] / "config.toml").write_text("[ui\nbroken")
    i18n.set_lang(None)
    assert i18n.lang() in ("uk", "en")  # зламаний файл не валить визначення мови


def test_plural_en_and_uk(en):
    assert i18n.plural(1, ("проєкт", "проєкти", "проєктів")) == "1 project"
    assert i18n.plural(5, ("проєкт", "проєкти", "проєктів")) == "5 projects"
    i18n.set_lang("uk")
    assert i18n.plural(22, ("проєкт", "проєкти", "проєктів")) == "22 проєкти"
    assert i18n.plural(11, ("проєкт", "проєкти", "проєктів")) == "11 проєктів"


# ---- повнота перекладу ----

def _source_strings():
    keys, plurals = set(), set()
    for f in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.args):
                continue
            if node.func.id in ("_", "N_") and isinstance(node.args[0], ast.Constant):
                keys.add(node.args[0].value)
            if node.func.id == "plural" and len(node.args) > 1 and isinstance(node.args[1], ast.Tuple):
                plurals.add(tuple(e.value for e in node.args[1].elts))
    return keys, plurals


def _fields(s: str) -> set:
    return {f for _, f, _, _ in string.Formatter().parse(s) if f}


def test_every_source_string_has_english():
    keys, plurals = _source_strings()
    assert sorted(k for k in keys if k not in EN) == []
    assert sorted(p for p in plurals if p not in PLURALS) == []


def test_translations_keep_placeholders_and_are_english():
    cyr = re.compile(r"[А-Яа-яІіЇїЄєҐґʼ]")
    for uk, en in EN.items():
        assert _fields(uk) == _fields(en), uk
        assert not cyr.search(en), en


# ---- англійський інтерфейс ----

def test_cli_help_in_english(en, capsys):
    from claude_dispatcher.cli import main

    with pytest.raises(SystemExit):
        main(["--help"])
    out = capsys.readouterr().out
    assert "Claude Code session dispatcher for macOS and Warp." in out and "list projects" in out
    assert not re.search(r"[а-яії]", out)


def test_cli_messages_in_english(en, tmp_env, tmp_path, capsys):
    from claude_dispatcher.cli import main

    assert main(["list"]) == 0
    assert "No projects yet" in capsys.readouterr().out
    assert main(["add", str(tmp_path / "idea")]) == 0
    assert capsys.readouterr().out.startswith("✔ Added: idea")
    assert main(["start", "nope", "--json"]) == 4
    assert json.loads(capsys.readouterr().out)["error"] == "Project “nope” not found"


def test_procs_json_values_in_english(en):
    from claude_dispatcher import procs

    assert procs.state_text("closed") == "session closed"
    assert procs.age_text(3 * 3600 + 120) == "3 h 2 min"
    assert procs.describe([(1, 0)], {1: procs.Proc(1, 0, 0, 0, 0.0, 0.0, "sh")}, {},
                          "while [ ! -f out.png ]; do sleep 1; done")[0] == "shell · waiting for out.png"


def test_dispatcher_name_and_cheatsheet_in_english(en, tmp_env, monkeypatch, capsys):
    from claude_dispatcher import dispatcher

    monkeypatch.setattr("shutil.which", lambda n: "/usr/local/bin/claude")
    seen = {}
    monkeypatch.setattr(dispatcher.os, "chdir", lambda p: None)
    monkeypatch.setattr(dispatcher.os, "execvp", lambda p, a: seen.setdefault("argv", a) and (_ for _ in ()).throw(SystemExit(0)))
    with pytest.raises(SystemExit):
        dispatcher.run(menu=False)
    assert seen["argv"][:4] == ["claude", "remote-control", "--name", "Dispatcher"]
    out = capsys.readouterr().out
    assert "what's running" in out and "≈450 MB" in out


def test_dispatcher_running_detects_both_names(monkeypatch):
    import subprocess

    from claude_dispatcher import sessions

    for name in ("Диспетчер", "Dispatcher"):
        out = f"  2 claude remote-control --name {name} --no-create-session-in-dir\n"
        monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a, 0, out, ""))
        assert sessions.dispatcher_running()


async def test_tui_home_in_english(en, tmp_env, monkeypatch):
    from claude_dispatcher import procs, sessions
    from claude_dispatcher.tui.app import CdpApp

    monkeypatch.setattr(sessions, "list_live", lambda: [])
    monkeypatch.setattr(sessions, "dispatcher_running", lambda: False)
    monkeypatch.setattr(procs, "scan", lambda sessions=None: [])
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(140, 40)) as pilot:
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        text = "\n".join(str(w.render()) for w in app.screen.query("Static"))
        assert "Live sessions" in text and "Phone dispatcher" in text and "quit" in text
        assert "0 projects" in text and "dispatcher not running" in text


async def test_tui_projects_and_survey_in_english(en, tmp_env, tmp_path):
    from claude_dispatcher import catalog
    from claude_dispatcher.tui.app import CdpApp

    catalog.load()
    catalog.add(tmp_path / "later", name="later")
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        card = app.screen.visible_cards()[0].content
        assert "not created yet" in str(card.renderables[2]) and "never launched" in str(card.renderables[3])
        await pilot.press("enter")
        body = str(app.screen.query_one("#survey-body").render())
        assert "Session:" in body and "continue last" in body and "new Warp tab" in body


# ---- хаб ----

def test_hub_template_follows_language(tmp_env, monkeypatch):
    from claude_dispatcher import dispatcher

    hub = dispatcher.ensure_hub()
    uk_text = (hub / "CLAUDE.md").read_text()
    assert "Відповідай українською" in uk_text
    settings = (hub / ".claude" / "settings.json").read_text()

    monkeypatch.setenv("CDP_LANG", "en")
    i18n.set_lang(None)
    dispatcher.ensure_hub()  # незмінений шаблон оновлюється й без --reset-hub
    en_text = (hub / "CLAUDE.md").read_text()
    assert en_text.startswith("# You are the dispatcher") and "Answer in English" in en_text
    assert (hub / ".claude" / "settings.json").read_text() == settings

    (hub / "CLAUDE.md").write_text("мій")
    monkeypatch.setenv("CDP_LANG", "uk")
    i18n.set_lang(None)
    dispatcher.ensure_hub()
    assert (hub / "CLAUDE.md").read_text() == "мій"  # змінений користувачем — не чіпаємо
    dispatcher.ensure_hub(force=True)
    assert (hub / "CLAUDE.md").read_text() == uk_text


def test_hub_variants_have_same_commands():
    uk = (SRC / "hub" / "CLAUDE.md").read_text()
    en = (SRC / "hub" / "CLAUDE.en.md").read_text()
    cmd = re.compile(r"`(\./cdp [^`]*)`")
    assert cmd.findall(uk) == cmd.findall(en)
    fields = re.compile(r"`([a-z_-]+)`")
    assert sorted(set(fields.findall(uk))) == sorted(set(fields.findall(en)))

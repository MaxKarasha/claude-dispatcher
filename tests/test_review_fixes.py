"""Тести на знахідки фінального рев'ю."""

import json
import os
import threading
from pathlib import Path

import pytest

from claude_dispatcher import catalog, config, launch, registry, tickets, warp
from claude_dispatcher.cli import main
from claude_dispatcher.config import Answers
from claude_dispatcher.paths import config_dir

from helpers import make_dir


@pytest.fixture
def proj(tmp_env, tmp_path, monkeypatch):
    monkeypatch.setenv("CDP_WARP_TAB_DIR", str(tmp_path / "tab_configs"))
    monkeypatch.setattr(launch.shutil, "which", lambda n: "/usr/local/bin/claude")
    a = make_dir(tmp_path, "proj")
    catalog.load()
    catalog.add(a, name="proj")
    return registry.load(use_cache=False)[0]


# C1: пізня вкладка після переходу на фон не запускає другу сесію
def test_late_tab_after_fallback_does_not_start_second_session(proj, monkeypatch):
    monkeypatch.setattr(launch, "TAB_TIMEOUT", 0.2)
    opened = {}
    monkeypatch.setattr(warp, "open_tab", lambda cwd, argv, title: opened.setdefault("tid", argv[-1]))
    execs = []
    monkeypatch.setattr(launch.os, "execvp", lambda p, a: execs.append(a))
    monkeypatch.setattr(launch.os, "chdir", lambda p: None)
    late = {}

    def fake_bg(argv, cwd, capture_output, text, timeout):
        with pytest.raises(SystemExit) as e:
            launch.run_ticket(opened["tid"])
        late["code"] = e.value.code

        class R:
            returncode, stdout, stderr = 0, "backgrounded · abcdef12 (idle)\n", ""
        return R()

    monkeypatch.setattr(launch.subprocess, "run", fake_bg)
    t = launch.start(proj, Answers(where="tab"))
    assert t.status == "in-background"
    assert execs == [] and late["code"] == 1


def test_tab_that_wins_claim_is_reported_started(proj, monkeypatch):
    monkeypatch.setattr(launch, "TAB_TIMEOUT", 0.2)
    monkeypatch.setattr(launch.os, "execvp", lambda p, a: None)
    monkeypatch.setattr(launch.os, "chdir", lambda p: None)

    def fake_open(cwd, argv, title):
        tid = argv[-1]
        assert tickets.claim(tid)  # вкладка встигла забрати квиток, але ще не записала started

    monkeypatch.setattr(warp, "open_tab", fake_open)
    monkeypatch.setattr(launch.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("фон не мав запускатись")))
    t = launch.start(proj, Answers(where="tab"))
    assert t.status != "in-background" and t.status != "failed"


# I1: відносні шляхи стають абсолютними
def test_add_relative_path_is_absolute(tmp_env, tmp_path, monkeypatch):
    d = make_dir(tmp_path, "here")
    monkeypatch.chdir(d)
    catalog.load()
    e = catalog.add(Path("."))
    assert e.path == d and e.name == "here"


# I2: назви з cdp list працюють у resolve
def test_resolve_accepts_display_name(tmp_env, tmp_path):
    w = make_dir(tmp_path, "work", "docs")
    catalog.load()
    catalog.add(w)
    catalog.add(make_dir(tmp_path, "home", "docs"))
    assert registry.resolve("docs (work)").path == w


# I3: зламаний projects.toml / config.toml не дає трасу
def test_broken_catalog_gives_json_error(tmp_env, capsys):
    (config_dir() / "projects.toml").write_text('[[project]]\nname = "a\n')
    assert main(["list", "--json"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "config-error" and "projects.toml" in out["error"]


def test_project_table_instead_of_array_is_ignored(tmp_env, tmp_path):
    (config_dir() / "projects.toml").write_text(f'[project]\nname = "a"\npath = "{tmp_path}"\n')
    assert catalog.load() == []


def test_config_bad_types_fall_back(tmp_env):
    (config_dir() / "config.toml").write_text('[survey]\nask = "where"\n[defaults]\nremote_control = "false"\npermission_mode = 5\n')
    c = config.load()
    assert c.ask == ["session", "remote_control", "where"]
    assert c.defaults.remote_control is True and c.permission_mode is None


# I4: неінтерактивний запуск ніколи не робить exec «тут»
def test_start_json_never_execs_here(proj, monkeypatch, capsys):
    config.save_answers(proj.path, Answers(where="here"))
    monkeypatch.setattr(launch, "exec_here", lambda *a, **k: (_ for _ in ()).throw(AssertionError("exec_here")))
    monkeypatch.setattr(launch, "start", lambda p, ans, **k: tickets.update(
        tickets.create(project=str(p.path), name=p.name, session="new", remote_control=True, where=ans.where,
                       permission_mode=None).id, status="started"))
    assert main(["start", str(proj.path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "started"


# I5: з диспетчера — недовірена тека дає зрозумілу відмову
def test_dispatcher_start_in_untrusted_folder_fails_with_reason(proj, tmp_env, monkeypatch):
    monkeypatch.setenv("CDP_ORIGIN", "dispatcher")
    tmp_env["claude_json"].write_text(json.dumps({"projects": {str(proj.path): {"hasTrustDialogAccepted": False}}}))
    monkeypatch.setattr(warp, "open_tab", lambda *a, **k: (_ for _ in ()).throw(AssertionError("не мав відкривати")))
    t = launch.start(proj, Answers(where="tab"))
    assert t.status == "failed" and "довір" in t.error


def test_trust_inherited_from_parent(proj, tmp_env):
    tmp_env["claude_json"].write_text(json.dumps({"projects": {str(proj.path.parent): {"hasTrustDialogAccepted": True}}}))
    assert launch.is_trusted(proj.path)


# I6: claude відсутній — квиток failed, а не started
def test_run_ticket_without_claude_marks_failed(proj, monkeypatch):
    monkeypatch.setattr(launch.shutil, "which", lambda n: None)
    t = tickets.create(project=str(proj.path), name="proj", session="new", remote_control=False, where="tab",
                       permission_mode=None)
    with pytest.raises(SystemExit) as e:
        launch.run_ticket(t.id)
    assert e.value.code == 127
    assert tickets.get(t.id).status == "failed" and "claude" in tickets.get(t.id).error


def test_run_ticket_missing_ticket_exits_cleanly(tmp_env):
    with pytest.raises(SystemExit) as e:
        launch.run_ticket("t-nope")
    assert e.value.code == 1

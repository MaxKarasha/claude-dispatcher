import json
import shlex
import threading

import pytest

from claude_dispatcher import catalog, launch, tickets, warp
from claude_dispatcher.cli import main
from claude_dispatcher.config import Answers
from claude_dispatcher.registry import load

from helpers import make_dir


@pytest.fixture
def proj(tmp_env, tmp_path, monkeypatch):
    monkeypatch.setenv("CDP_WARP_TAB_DIR", str(tmp_path / "tab_configs"))
    a = make_dir(tmp_path, "0. My projects", "нотатки")
    catalog.load()
    catalog.add(a, name="нотатки")
    return load(use_cache=False)[0]


def _ticket(**kw):
    base = dict(project="/x", name="shop", session="new", remote_control=False, where="here", permission_mode=None)
    base.update(kw)
    return tickets.create(**base)


@pytest.mark.parametrize(
    "rc, session, pm, expected",
    [
        (False, "new", None, ["claude", "-n", "shop"]),
        (True, "new", None, ["claude", "-n", "shop", "--remote-control", "shop"]),
        (False, "continue", None, ["claude", "-n", "shop", "-c"]),
        (True, "continue", "acceptEdits", ["claude", "-n", "shop", "--remote-control", "shop", "-c", "--permission-mode", "acceptEdits"]),
    ],
)
def test_claude_args_matrix(tmp_env, rc, session, pm, expected):
    t = _ticket(remote_control=rc, session=session, permission_mode=pm)
    assert launch.claude_args(t) == expected
    assert launch.claude_args(t, background=True)[:2] == ["claude", "--bg"]


def test_tab_start_waits_for_run_and_reports_started(proj, monkeypatch):
    def fake_open(cwd, argv, title):
        tid = argv[-1]
        threading.Timer(0.2, lambda: tickets.update(tid, status="started")).start()
    monkeypatch.setattr(warp, "open_tab", fake_open)
    t = launch.start(proj, Answers(where="tab"))
    assert t.status == "started" and t.where == "tab"


def test_tab_timeout_falls_back_to_background(proj, monkeypatch):
    monkeypatch.setattr(launch, "TAB_TIMEOUT", 0.3)
    monkeypatch.setattr(warp, "open_tab", lambda cwd, argv, title: None)
    calls = []

    def fake_run(argv, cwd, capture_output, text, timeout):
        calls.append((argv, cwd))
        class R:
            returncode = 0
            stdout = "Starting background service…\nbackgrounded · 378e5faa (idle — send a prompt to start)\n"
            stderr = ""
        return R()
    monkeypatch.setattr(launch.subprocess, "run", fake_run)
    t = launch.start(proj, Answers(where="tab", remote_control=True))
    assert t.status == "in-background" and t.bg_session_id == "378e5faa"
    assert calls[0][0][:2] == ["claude", "--bg"] and calls[0][1] == proj.path


def test_background_untrusted_reports_reason(proj, monkeypatch):
    monkeypatch.setattr(launch, "TAB_TIMEOUT", 0.1)
    monkeypatch.setattr(warp, "open_tab", lambda cwd, argv, title: None)

    def fake_run(*a, **kw):
        class R:
            returncode = 1
            stdout = "Workspace not trusted. Run `claude` in /x once and accept the trust prompt, then retry.\n"
            stderr = ""
        return R()
    monkeypatch.setattr(launch.subprocess, "run", fake_run)
    t = launch.start(proj, Answers(where="tab"))
    assert t.status == "failed" and "довір" in t.error


def test_open_tab_quotes_path_with_space_and_cyrillic(tmp_path, monkeypatch):
    monkeypatch.setenv("CDP_WARP_TAB_DIR", str(tmp_path / "tc"))
    opened = []
    monkeypatch.setattr(warp.subprocess, "run", lambda argv, check: opened.append(argv))
    cwd = make_dir(tmp_path, "0. My projects", "нотатки")
    argv = ["/opt/my venv/bin/python", "-m", "claude_dispatcher", "_run", "t-1"]
    cfg = warp.open_tab(cwd, argv, title="нотатки")
    import tomlkit
    doc = tomlkit.parse(cfg.read_text()).unwrap()
    assert doc["panes"][0]["directory"] == str(cwd)
    cmd = doc["panes"][0]["commands"][0]
    assert cmd.startswith(shlex.join(argv) + ";")
    assert shlex.split(cmd.split(";")[0]) == argv
    assert opened == [["open", f"warp://tab_config/{cfg.stem}"]]


def test_run_ticket_marks_started_and_execs(proj, monkeypatch):
    monkeypatch.setattr(launch.shutil, "which", lambda n: "/usr/local/bin/claude")
    t = _ticket(project=str(proj.path), name="нотатки", where="tab")
    seen = {}
    monkeypatch.setattr(launch.os, "chdir", lambda p: seen.setdefault("cwd", p))
    def fake_exec(prog, argv):
        seen["argv"] = argv
        raise SystemExit(0)
    monkeypatch.setattr(launch.os, "execvp", fake_exec)
    with pytest.raises(SystemExit):
        launch.run_ticket(t.id)
    assert tickets.get(t.id).status == "started"
    assert seen["cwd"] == proj.path and seen["argv"][0] == "claude"


def test_cli_start_json_ambiguous_exit_3(tmp_env, tmp_path, capsys):
    catalog.load()
    catalog.add(make_dir(tmp_path, "work", "docs"))
    catalog.add(make_dir(tmp_path, "home", "docs"))
    code = main(["start", "docs", "--tab", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 3 and out["status"] == "ambiguous" and len(out["candidates"]) == 2


def test_open_tab_closes_tab_when_claude_exits_cleanly(tmp_path, monkeypatch):
    """/exit (0), Ctrl+C (130) чи `cdp stop` (143) — вкладка закривається; помилка запуску — лишається."""
    import subprocess as sp
    run = sp.run
    monkeypatch.setenv("CDP_WARP_TAB_DIR", str(tmp_path / "tc"))
    monkeypatch.setattr(warp.subprocess, "run", lambda argv, check: None)
    cfg = warp.open_tab(tmp_path, ["true"], title="t")
    import tomlkit
    tail = tomlkit.parse(cfg.read_text()).unwrap()["panes"][0]["commands"][0].split(";", 1)[1]
    for code, closes in ((0, True), (130, True), (143, True), (1, False), (127, False)):
        r = run(["/bin/zsh", "-c", f"(exit {code});{tail}; echo STILL-OPEN"], capture_output=True, text=True)
        assert ("STILL-OPEN" not in r.stdout) == closes, code

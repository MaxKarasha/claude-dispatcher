import json
from pathlib import Path

import pytest

from claude_dispatcher import sessions, tickets, warp
from claude_dispatcher.cli import main

FIX = (Path(__file__).parent / "fixtures" / "agents.json").read_text()


class R:
    def __init__(self, stdout="", returncode=0):
        self.stdout, self.returncode, self.stderr = stdout, returncode, ""


@pytest.fixture
def fake(tmp_env, monkeypatch):
    calls = []

    def run(argv, *a, **kw):
        calls.append(argv)
        if argv[:3] == ["claude", "agents", "--json"]:
            return R(FIX)
        if argv[0] == "ps":
            return R("  101 512000\n  102 400000\n  103 100\n")
        if argv[:2] == ["claude", "stop"]:
            return R("stopped")
        raise AssertionError(argv)

    monkeypatch.setattr(sessions.subprocess, "run", run)
    return calls


def test_parses_agents_fixture(fake):
    ss = sessions.list_live()
    assert {s.name for s in ss} == {"blog", "shop-api", "mobile-app", "infra"}
    shop = next(s for s in ss if s.name == "shop-api")
    assert shop.kind == "background" and shop.short_id == "378e5faa" and shop.cwd == Path("/work/shop-api")


def test_background_first_then_newest(fake):
    assert [s.name for s in sessions.list_live()] == ["shop-api", "infra", "mobile-app", "blog"]


def test_rss_attached_from_ps(fake):
    by = {s.name: s for s in sessions.list_live()}
    assert by["blog"].rss_mb == 500.0 and by["infra"].rss_mb is None


def test_from_phone_via_ticket(fake):
    t = tickets.create(project="/work/shop-api", name="shop-api", session="new", remote_control=True,
                       where="tab", permission_mode=None, origin="dispatcher")
    tickets.update(t.id, status="in-background", bg_session_id="378e5faa")
    by = {s.name: s for s in sessions.list_live()}
    assert by["shop-api"].from_phone is True and by["infra"].from_phone is False


def test_claude_missing_raises_unavailable(tmp_env, monkeypatch):
    def run(*a, **kw):
        raise FileNotFoundError("claude")
    monkeypatch.setattr(sessions.subprocess, "run", run)
    with pytest.raises(sessions.SessionsUnavailable) as e:
        sessions.list_live()
    assert "claude" in str(e.value)


def test_bad_json_raises_unavailable(tmp_env, monkeypatch):
    monkeypatch.setattr(sessions.subprocess, "run", lambda *a, **kw: R("not json"))
    with pytest.raises(sessions.SessionsUnavailable):
        sessions.list_live()


def test_open_interactive_rejected(fake):
    s = next(s for s in sessions.list_live() if s.kind == "interactive")
    with pytest.raises(ValueError):
        sessions.open_in_tab(s)


def test_open_background_attaches_in_tab(fake, monkeypatch):
    opened = []
    monkeypatch.setattr(warp, "open_tab", lambda cwd, argv, title: opened.append((cwd, argv, title)))
    s = next(s for s in sessions.list_live() if s.name == "shop-api")
    sessions.open_in_tab(s)
    assert opened == [(Path("/work/shop-api"), ["claude", "attach", "378e5faa"], "shop-api")]


def test_stop_background(fake):
    s = next(s for s in sessions.list_live() if s.name == "infra")
    sessions.stop(s)
    assert ["claude", "stop", "9de56eac"] in fake


def test_cli_sessions_json_shape(fake, capsys):
    assert main(["sessions", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0] == {"id": "378e5faa", "name": "shop-api", "path": "/work/shop-api", "kind": "background",
                       "status": "idle", "started_at": data[0]["started_at"], "rss_mb": 390.6, "project": None,
                       "from_phone": False, "closable": True, "protected": None}


def test_dispatcher_running_detects_server(tmp_env, monkeypatch):
    out = "  1 /bin/zsh\n  2 claude remote-control --name Диспетчер --no-create-session-in-dir\n"
    monkeypatch.setattr(sessions.subprocess, "run", lambda *a, **k: R(out))
    assert sessions.dispatcher_running() is True
    monkeypatch.setattr(sessions.subprocess, "run", lambda *a, **k: R("  1 /bin/zsh\n"))
    assert sessions.dispatcher_running() is False


@pytest.fixture
def killer(fake, monkeypatch):
    """Підміняє os.kill: процес «завершується» після SIGTERM."""
    import signal
    alive, sent = {101, 102, 103, 104}, []

    def kill(pid, sig):
        if pid not in alive:
            raise ProcessLookupError(pid)
        sent.append((pid, sig))
        if sig in (signal.SIGTERM, signal.SIGKILL):
            alive.discard(pid)
    monkeypatch.setattr(sessions.os, "kill", kill)
    monkeypatch.setattr(sessions, "_ancestors", lambda: {1, 999})
    return sent


def test_stop_interactive_sends_sigterm(killer):
    import signal
    s = next(s for s in sessions.list_live() if s.name == "blog")
    sessions.stop(s)
    assert (101, signal.SIGTERM) in killer


def test_dispatcher_session_is_protected(killer, monkeypatch, tmp_env):
    from claude_dispatcher import dispatcher
    data = json.loads(FIX)
    data[0]["cwd"] = str(dispatcher.hub_dir())
    monkeypatch.setattr(sessions, "_agents", lambda: data)
    s = next(s for s in sessions.list_live() if s.name == "blog")
    assert s.protected and "диспетчер" in s.protected
    with pytest.raises(ValueError):
        sessions.stop(s)
    assert killer == []
    assert sessions.to_json(s)["closable"] is False


def test_own_session_is_protected(killer, monkeypatch):
    monkeypatch.setattr(sessions, "_ancestors", lambda: {103})
    s = next(s for s in sessions.list_live() if s.name == "mobile-app")
    assert s.protected
    with pytest.raises(ValueError):
        sessions.stop(s)
    assert killer == []


def test_stop_interactive_refuses_if_session_already_gone(killer, monkeypatch):
    s = next(s for s in sessions.list_live() if s.name == "blog")
    monkeypatch.setattr(sessions, "_agents", lambda: [d for d in json.loads(FIX) if d["pid"] != 101])
    with pytest.raises(LookupError):
        sessions.stop(s)
    assert killer == []


def test_cli_stop_json(killer, capsys):
    assert main(["stop", "blog", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": "stopped", "id": "8e04c1ce", "name": "blog"}


def test_cli_stop_unknown_json(killer, capsys):
    assert main(["stop", "nope", "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "failed" and out["error"]


def test_ancestors_includes_own_pid():
    import os
    assert os.getpid() in sessions._ancestors()

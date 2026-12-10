import pytest

from claude_dispatcher.cli import main


def test_help_lists_commands(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    for cmd in ("list", "start", "sessions", "open", "status", "dispatcher"):
        assert cmd in out


import json as _json

from claude_dispatcher import catalog, registry
from claude_dispatcher.paths import config_dir

from helpers import add_history, make_dir


def test_display_names_disambiguates(tmp_env, tmp_path):
    catalog.load()
    catalog.add(make_dir(tmp_path, "work", "docs"))
    catalog.add(make_dir(tmp_path, "home", "docs"))
    catalog.add(make_dir(tmp_path, "blog"))
    names = registry.display_names(registry.load(use_cache=False))
    assert sorted(names.values()) == ["blog", "docs (home)", "docs (work)"]


def test_list_json_shape_and_order(tmp_env, tmp_path, capsys):
    a, b = make_dir(tmp_path, "a"), make_dir(tmp_path, "b")
    add_history(tmp_env["claude"], a, mtime=1_700_000_000)
    add_history(tmp_env["claude"], b, mtime=1_700_000_500, session="s2")
    assert main(["list", "--json"]) == 0
    data = _json.loads(capsys.readouterr().out)
    assert [d["name"] for d in data] == ["b", "a"]
    assert set(data[0]) == {"name", "path", "repo", "branch", "last_used", "pinned", "exists"}


def test_list_text_numbered(tmp_env, tmp_path, capsys):
    catalog.load()
    catalog.add(make_dir(tmp_path, "a"))
    main(["list"])
    assert capsys.readouterr().out.startswith(" 1  a")


def test_add_rename_archive_unarchive_roundtrip(tmp_env, tmp_path, capsys):
    catalog.load()
    p = tmp_path / "new-idea"
    assert main(["add", str(p), "--name", "Ідея"]) == 0
    assert main(["rename", "Ідея", "Нова ідея"]) == 0
    assert "Нова ідея" in (config_dir() / "projects.toml").read_text()
    assert main(["archive", "Нова ідея"]) == 0
    assert registry.load(use_cache=False) == []
    assert main(["list", "--archived", "--json"]) == 0
    capsys.readouterr()
    assert main(["unarchive", "Нова ідея"]) == 0
    assert [x.name for x in registry.load(use_cache=False)] == ["Нова ідея"]


def test_rename_ambiguous_exit_3(tmp_env, tmp_path):
    catalog.load()
    catalog.add(make_dir(tmp_path, "work", "docs"))
    catalog.add(make_dir(tmp_path, "home", "docs"))
    assert main(["rename", "docs", "x"]) == 3


def test_bare_cdp_and_query_open_tui(tmp_env, monkeypatch):
    import claude_dispatcher.tui.app as tui_app

    calls = []
    monkeypatch.setattr(tui_app, "run", lambda initial_query=None, start_screen="projects": calls.append((initial_query, start_screen)) or 0)
    assert main([]) == 0
    assert main(["acme", "api"]) == 0
    assert main(["p"]) == 0
    assert calls == [(None, "home"), ("acme api", "projects"), (None, "projects")]


def test_summary_json_shape(tmp_env, tmp_path, monkeypatch, capsys):
    from claude_dispatcher import sessions
    a = make_dir(tmp_path, "a")
    add_history(tmp_env["claude"], a)
    monkeypatch.setattr(sessions, "list_live", lambda: [])
    monkeypatch.setattr(sessions, "dispatcher_running", lambda: True)
    from claude_dispatcher import procs
    monkeypatch.setattr(procs, "scan", lambda sessions=None: [])
    assert main(["summary", "--json"]) == 0
    d = _json.loads(capsys.readouterr().out)
    assert d["projects"] == 1 and d["sessions"] == 0 and d["background"] == 0 and d["orphaned_procs"] == 0
    assert d["dispatcher"] is True and d["recent"][0]["name"] == "a"

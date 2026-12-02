import time

import pytest

from claude_dispatcher import catalog, history
from claude_dispatcher.paths import config_dir

from helpers import add_history, make_dir


def test_first_run_creates_file_from_history(tmp_env, tmp_path):
    a = make_dir(tmp_path, "code", "shop-api")
    add_history(tmp_env["claude"], a)
    entries = catalog.load()
    assert [e.name for e in entries] == ["shop-api"]
    assert (config_dir() / "projects.toml").exists()


def test_sync_appends_only_new_paths(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    add_history(tmp_env["claude"], a)
    catalog.load()
    b = make_dir(tmp_path, "b")
    add_history(tmp_env["claude"], b)
    new = catalog.sync_from_history()
    assert [e.name for e in new] == ["b"]
    assert [e.name for e in catalog.load()] == ["a", "b"]


def test_sync_never_touches_renamed_or_archived(tmp_env, tmp_path):
    a, b = make_dir(tmp_path, "a"), make_dir(tmp_path, "b")
    add_history(tmp_env["claude"], a)
    add_history(tmp_env["claude"], b, session="s2")
    catalog.load()
    catalog.update(a, name="Мій A")
    catalog.update(b, archived=True)
    assert catalog.sync_from_history() == []
    by_path = {e.path: e for e in catalog.load()}
    assert by_path[a].name == "Мій A"
    assert by_path[b].archived is True


def test_update_preserves_user_comments(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    f = config_dir() / "projects.toml"
    f.write_text(f'# мій коментар\n\n[[project]]\nname = "a"\npath = "{a}"  # шлях\n')
    catalog.update(a, pinned=True)
    text = f.read_text()
    assert "# мій коментар" in text and "# шлях" in text
    assert catalog.load()[0].pinned is True


def test_add_future_project_nonexistent_path(tmp_env, tmp_path):
    catalog.load()
    e = catalog.add(tmp_path / "new-idea", name="new-idea")
    assert e.name == "new-idea"
    assert any(x.path == tmp_path / "new-idea" for x in catalog.load())


def test_add_duplicate_path_raises(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    catalog.load()
    catalog.add(a)
    with pytest.raises(ValueError):
        catalog.add(a)


def test_history_cwd_from_first_line_with_cwd(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    add_history(tmp_env["claude"], a, first_lines=2)
    assert list(history.scan()) == [a]


def test_history_skips_corrupt_and_empty_jsonl(tmp_env, tmp_path):
    d = tmp_env["claude"] / "projects" / "x"
    d.mkdir(parents=True)
    (d / "empty.jsonl").write_text("")
    (d / "bad.jsonl").write_text('{"cwd": "/trunc')
    a = make_dir(tmp_path, "a")
    add_history(tmp_env["claude"], a)
    assert list(history.scan()) == [a]


def test_history_reads_only_head(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    f = add_history(tmp_env["claude"], a)
    with f.open("a") as fh:
        line = '{"type":"assistant","message":"' + "x" * 1000 + '"}\n'
        for _ in range(50_000):
            fh.write(line)
    t = time.perf_counter()
    assert list(history.scan()) == [a]
    assert time.perf_counter() - t < 1.0


def test_path_with_space_and_cyrillic(tmp_env, tmp_path):
    a = make_dir(tmp_path, "0. My projects", "нотатки")
    add_history(tmp_env["claude"], a)
    entries = catalog.load()
    assert entries[0].path == a and entries[0].name == "нотатки"
    catalog.update(a, name="Нотатки 2026")
    assert catalog.load()[0].name == "Нотатки 2026"


def test_history_includes_paths_from_claude_json(tmp_env, tmp_path):
    import json, os, re
    a = make_dir(tmp_path, "R&D. AI notes")
    hist = tmp_env["claude"] / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(a))
    hist.mkdir(parents=True)
    os.utime(hist, (1_700_000_000, 1_700_000_000))
    gone = tmp_path / "gone"
    tmp_env["claude_json"].write_text(json.dumps({"projects": {str(a): {}, str(gone): {}}, "oauthAccount": {"x": 1}}))
    found = history.scan()
    assert list(found) == [a, gone]
    assert found[a].timestamp() == 1_700_000_000
    assert [e.path for e in catalog.load()] == [a]


def test_claude_json_skips_root_and_home(tmp_env):
    import json
    from pathlib import Path
    tmp_env["claude_json"].write_text(json.dumps({"projects": {"/": {}, str(Path.home()): {}}}))
    assert history.scan() == {}


def test_sync_skips_dispatcher_hub(tmp_env):
    hub = config_dir() / "hub"
    hub.mkdir(parents=True)
    add_history(tmp_env["claude"], hub)
    assert catalog.sync_from_history() == []

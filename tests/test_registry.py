import time

import pytest

from claude_dispatcher import catalog, registry

from helpers import add_history, make_dir


def _repo(root, branch):
    g = root / ".git"
    g.mkdir(exist_ok=True)
    (g / "HEAD").write_text(f"ref: refs/heads/{branch}\n")
    (g / "config").write_text('[remote "origin"]\n\turl = git@github.com:acme/x.git\n')


def test_archived_hidden_by_default_and_listed_with_flag(tmp_env, tmp_path):
    a, b = make_dir(tmp_path, "a"), make_dir(tmp_path, "b")
    add_history(tmp_env["claude"], a)
    add_history(tmp_env["claude"], b, session="s2")
    catalog.load()
    catalog.update(b, archived=True)
    assert [p.name for p in registry.load(use_cache=False)] == ["a"]
    assert [p.name for p in registry.load(use_cache=False, archived=True)] == ["b"]


def test_future_project_exists_false(tmp_env, tmp_path):
    catalog.load()
    catalog.add(tmp_path / "later", name="later")
    [p] = registry.load(use_cache=False)
    assert p.exists is False and p.repo is None


def test_pinned_first_then_recent_then_never_used(tmp_env, tmp_path):
    now = time.time()
    old, new, pin = make_dir(tmp_path, "old"), make_dir(tmp_path, "new"), make_dir(tmp_path, "pin")
    add_history(tmp_env["claude"], old, mtime=now - 3600)
    add_history(tmp_env["claude"], new, mtime=now - 60, session="s2")
    add_history(tmp_env["claude"], pin, mtime=now - 7200, session="s3")
    catalog.load()
    catalog.add(tmp_path / "never")
    catalog.update(pin, pinned=True)
    assert [p.name for p in registry.load(use_cache=False)] == ["pin", "new", "old", "never"]


def test_resolve_ambiguous_same_basename(tmp_env, tmp_path):
    w, h = make_dir(tmp_path, "work", "docs"), make_dir(tmp_path, "home", "docs")
    catalog.load()
    catalog.add(w)
    catalog.add(h)
    with pytest.raises(registry.AmbiguousProject) as e:
        registry.resolve("docs")
    assert {p.path for p in e.value.candidates} == {w, h}
    assert registry.resolve(str(w)).path == w


def test_resolve_not_found(tmp_env, tmp_path):
    catalog.load()
    with pytest.raises(registry.ProjectNotFound):
        registry.resolve("nope")


def test_cache_used_when_fresh(tmp_env, tmp_path):
    a = make_dir(tmp_path, "a")
    _repo(a, "main")
    add_history(tmp_env["claude"], a)
    assert registry.load()[0].branch == "main"
    _repo(a, "dev")
    assert registry.load()[0].branch == "main"
    assert registry.load(use_cache=False)[0].branch == "dev"

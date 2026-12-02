import pytest


@pytest.fixture
def tmp_env(tmp_path, monkeypatch):
    """Перенаправляє config, state і теку Claude на тимчасові теки."""
    dirs = {name: tmp_path / name for name in ("config", "state", "claude")}
    for d in dirs.values():
        d.mkdir()
    monkeypatch.setenv("CDP_CONFIG_DIR", str(dirs["config"]))
    monkeypatch.setenv("CDP_STATE_DIR", str(dirs["state"]))
    monkeypatch.setenv("CDP_CLAUDE_DIR", str(dirs["claude"]))
    monkeypatch.setenv("CDP_CLAUDE_JSON", str(tmp_path / "claude.json"))
    dirs["claude_json"] = tmp_path / "claude.json"
    return dirs

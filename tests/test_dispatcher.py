import json
import os

import pytest

from claude_dispatcher import dispatcher
from claude_dispatcher.paths import config_dir


def test_ensure_hub_creates_files(tmp_env):
    hub = dispatcher.ensure_hub()
    assert hub == config_dir() / "hub"
    assert "диспетчер" in (hub / "CLAUDE.md").read_text().lower()
    wrapper = hub / "cdp"
    assert os.access(wrapper, os.X_OK) and "claude_dispatcher" in wrapper.read_text()


def test_ensure_hub_keeps_user_edits(tmp_env):
    hub = dispatcher.ensure_hub()
    (hub / "CLAUDE.md").write_text("моє")
    dispatcher.ensure_hub()
    assert (hub / "CLAUDE.md").read_text() == "моє"
    dispatcher.ensure_hub(force=True)
    assert (hub / "CLAUDE.md").read_text() != "моє"


def test_hub_settings_allow_only_cdp(tmp_env):
    hub = dispatcher.ensure_hub()
    s = json.loads((hub / ".claude" / "settings.json").read_text())
    assert s["permissions"]["allow"] == ["Bash(./cdp list*)", "Bash(./cdp sessions*)", "Bash(./cdp start*)", "Bash(./cdp status*)"]
    assert s["env"]["CDP_ORIGIN"] == "dispatcher"


def test_run_execs_remote_control_in_hub(tmp_env, monkeypatch, capsys):
    monkeypatch.setattr("shutil.which", lambda n: "/usr/local/bin/claude")
    seen = {}
    monkeypatch.setattr(dispatcher.os, "chdir", lambda p: seen.setdefault("cwd", p))

    def fake_exec(prog, argv):
        seen["argv"] = argv
        raise SystemExit(0)

    monkeypatch.setattr(dispatcher.os, "execvp", fake_exec)
    with pytest.raises(SystemExit):
        dispatcher.run()
    assert seen["cwd"] == config_dir() / "hub"
    assert seen["argv"] == ["claude", "remote-control", "--name", "Диспетчер", "--no-create-session-in-dir"]
    assert "Диспетчер" in capsys.readouterr().out


def test_run_without_claude_exits_127(tmp_env, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda n: None)
    with pytest.raises(SystemExit) as e:
        dispatcher.run()
    assert e.value.code == 127

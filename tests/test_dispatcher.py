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
    assert s["permissions"]["allow"] == ["Bash(./cdp summary*)", "Bash(./cdp list*)", "Bash(./cdp sessions*)", "Bash(./cdp start*)", "Bash(./cdp open*)", "Bash(./cdp status*)"]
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
    assert seen["argv"] == ["claude", "remote-control", "--name", "Диспетчер",
                            "--remote-control-session-name-prefix", "Диспетчер"]
    assert "Диспетчер" in capsys.readouterr().out


def test_run_without_claude_exits_127(tmp_env, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda n: None)
    with pytest.raises(SystemExit) as e:
        dispatcher.run()
    assert e.value.code == 127


def test_hub_menu_and_new_commands(tmp_env):
    hub = dispatcher.ensure_hub()
    text = (hub / "CLAUDE.md").read_text()
    assert "меню" in text.lower() and "./cdp summary --json" in text
    allow = json.loads((hub / ".claude" / "settings.json").read_text())["permissions"]["allow"]
    assert "Bash(./cdp summary*)" in allow and "Bash(./cdp open*)" in allow


def test_ensure_hub_upgrades_unmodified_old_template(tmp_env):
    hub = dispatcher.ensure_hub()
    old = "# стара версія шаблону\n"
    (hub / "CLAUDE.md").write_text(old)
    dispatcher._remember(hub, "CLAUDE.md", old)  # так, ніби її записав cdp
    dispatcher.ensure_hub()
    assert (hub / "CLAUDE.md").read_text() != old


def test_run_prints_phone_cheatsheet(tmp_env, monkeypatch, capsys):
    monkeypatch.setattr("shutil.which", lambda n: "/usr/local/bin/claude")
    monkeypatch.setattr(dispatcher.os, "chdir", lambda p: None)
    monkeypatch.setattr(dispatcher.os, "execvp", lambda p, a: (_ for _ in ()).throw(SystemExit(0)))
    with pytest.raises(SystemExit):
        dispatcher.run()
    out = capsys.readouterr().out
    assert "Диспетчер" in out and "що працює" in out and "≈450 МБ" in out


def test_ensure_hub_upgrades_known_old_release_template(tmp_env):
    import subprocess
    hub = dispatcher.hub_dir()
    (hub / ".claude").mkdir(parents=True)
    old = subprocess.run(["git", "show", "v0.1.0:src/claude_dispatcher/hub/CLAUDE.md"], capture_output=True, text=True).stdout
    if not old:
        pytest.skip("немає тега v0.1.0")
    (hub / "CLAUDE.md").write_text(old)
    dispatcher.ensure_hub()
    assert "AskUserQuestion" in (hub / "CLAUDE.md").read_text()


def test_hub_uses_fast_model_and_injects_summary_on_start(tmp_env):
    hub = dispatcher.ensure_hub()
    s = json.loads((hub / ".claude" / "settings.json").read_text())
    assert s["model"] == "haiku"
    cmd = s["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert "cdp" in cmd and "summary" in cmd
    text = (hub / "CLAUDE.md").read_text()
    assert "першому повідомленні" in text


def test_run_light_has_no_idle_session(tmp_env, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda n: "/usr/local/bin/claude")
    monkeypatch.setattr(dispatcher.os, "chdir", lambda p: None)
    seen = {}
    monkeypatch.setattr(dispatcher.os, "execvp", lambda p, a: (seen.setdefault("argv", a), (_ for _ in ()).throw(SystemExit(0))))
    with pytest.raises(SystemExit):
        dispatcher.run(light=True)
    assert "--no-create-session-in-dir" in seen["argv"]


def test_hub_menu_uses_buttons(tmp_env):
    text = (dispatcher.ensure_hub() / "CLAUDE.md").read_text()
    assert "AskUserQuestion" in text and "Інше" in text


def test_cli_dispatcher_light_flag(tmp_env, monkeypatch):
    from claude_dispatcher.cli import main
    calls = []
    monkeypatch.setattr(dispatcher, "run", lambda light=False: calls.append(light) or (_ for _ in ()).throw(SystemExit(0)))
    with pytest.raises(SystemExit):
        main(["dispatcher", "--light"])
    assert calls == [True]

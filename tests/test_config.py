from claude_dispatcher import config
from claude_dispatcher.paths import config_dir


def test_defaults_when_no_file(tmp_env):
    c = config.load()
    assert c.ask == ["session", "remote_control", "where"]
    assert c.defaults == config.Answers(session="new", remote_control=True, where="here")


def test_config_file_overrides(tmp_env):
    (config_dir() / "config.toml").write_text('[survey]\nask = ["where"]\n[defaults]\nwhere = "tab"\nremote_control = false\n')
    c = config.load()
    assert c.ask == ["where"]
    assert c.defaults == config.Answers(session="new", remote_control=False, where="tab")


def test_answers_roundtrip(tmp_env, tmp_path):
    p = tmp_path / "проєкт з пробілом"
    assert config.load_answers(p) is None
    a = config.Answers(session="continue", remote_control=False, where="tab")
    config.save_answers(p, a)
    assert config.load_answers(p) == a

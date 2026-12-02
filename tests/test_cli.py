import pytest

from claude_dispatcher.cli import main


def test_help_lists_commands(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    for cmd in ("list", "start", "sessions", "open", "status", "dispatcher"):
        assert cmd in out

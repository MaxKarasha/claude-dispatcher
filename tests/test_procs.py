import os
import signal
from pathlib import Path

import pytest

from claude_dispatcher import catalog, procs
from claude_dispatcher.cli import main
from claude_dispatcher.sessions import LiveSession

from helpers import make_dir

ME = os.getuid()
START = "Wed Dec  2 21:51:14 2026"
WRAP = ("/bin/zsh -c source /Users/x/.claude/shell-snapshots/snapshot-zsh-1-abc.sh 2>/dev/null || true && "
        "eval 'cd \"/work/shop\"; npm run dev -- --port 5310' < /dev/null && pwd -P >| /tmp/claude-1-cwd")


class R:
    def __init__(self, stdout=""):
        self.stdout, self.returncode, self.stderr = stdout, 0, ""


def ps_line(pid, ppid, cmd, uid=ME, rss=10240, cpu=0.0, start=START):
    return f"{pid:>6} {ppid:>6} {uid:>4} {rss:>7} {cpu:>4} {start} {cmd}"


def live(pid, name, short):
    from datetime import datetime
    return LiveSession(pid=pid, short_id=short, session_id=short + "-full", name=name, cwd=Path("/work/shop"),
                       kind="interactive", status="idle", started_at=datetime.now(), rss_mb=300.0,
                       project=name, from_phone=False)


@pytest.fixture
def world(tmp_env, tmp_path, monkeypatch):
    """Фейкова система: сесія shop (PID 100) з dev-сервером і осиротілий процес у теці blog."""
    shop, blog = make_dir(tmp_path, "shop"), make_dir(tmp_path, "blog")
    catalog.add(shop, name="shop")
    catalog.add(blog, name="blog")
    w = {
        "ps": [
            ps_line(1, 0, "/sbin/launchd", uid=0),
            ps_line(100, 50, "claude -n shop"),
            ps_line(200, 100, WRAP),
            ps_line(201, 200, "npm run dev -- --port 5310"),
            ps_line(202, 201, "node /work/shop/node_modules/.bin/vite --port 5310", rss=204800, cpu=12.5),
            ps_line(210, 100, "npx -y some-mcp-server"),  # MCP, не від Bash — не показуємо
            ps_line(300, 1, "python3 -m http.server 8000"),
            ps_line(301, 1, "/System/Library/CoreServices/Foo"),
            ps_line(302, 1, "/Applications/Warp.app/Contents/MacOS/stable"),
            ps_line(303, 1, "node stray.js"),  # тека не з проєкту
        ],
        "cwd": {200: shop, 300: blog, 303: Path("/tmp")},
        "ports": {202: [5310], 300: [8000]},
        "sessions": [live(100, "shop", "aaaa1111")],
    }

    def run(argv, *a, **kw):
        if argv[0] == "ps":
            return R("\n".join(w["ps"]) + "\n")
        if argv[:4] == ["lsof", "-a", "-d", "cwd"]:
            pids = set(map(int, argv[-1].split(",")))
            return R("".join(f"p{p}\nfcwd\nn{c}\n" for p, c in w["cwd"].items() if p in pids))
        if argv[0] == "lsof":
            return R("".join(f"p{p}\n" + "".join(f"f1\nn*:{port}\n" for port in ps_) for p, ps_ in w["ports"].items()))
        raise AssertionError(argv)

    monkeypatch.setattr(procs.subprocess, "run", run)
    monkeypatch.setattr(procs.os, "getpid", lambda: 99999)
    return w


def by_pid(groups):
    return {g.pid: g for g in groups}


def test_finds_bash_children_of_live_session_and_orphans_in_projects(world):
    gs = by_pid(procs.scan(sessions=world["sessions"]))
    assert set(gs) == {200, 300}
    dev = gs[200]
    assert dev.state == "active" and dev.session.name == "shop"
    assert dev.label == "npm run dev -- --port 5310"
    assert set(dev.pids) == {200, 201, 202}
    assert dev.ports == [5310] and dev.rss_mb == 220.0 and dev.cpu == 12.5
    stray = gs[300]
    assert stray.state == "unknown" and stray.session is None and stray.project == "blog" and stray.ports == [8000]


def test_orphans_first(world):
    assert [g.pid for g in procs.scan(sessions=world["sessions"])][0] == 300


def test_remembers_session_after_it_closes(world):
    procs.scan(sessions=world["sessions"])
    # сесію закрили: обгортка й npm померли, vite осиротів
    world["ps"] = [l for l in world["ps"] if not l.split()[0] in ("100", "200", "201", "210")]
    world["ps"] = [l.replace("   202    201", "   202      1") for l in world["ps"]]
    world["cwd"][202] = world["cwd"][200]
    g = by_pid(procs.scan(sessions=[]))[202]
    assert g.state == "closed" and g.session.name == "shop" and g.project == "shop"


def test_detached_while_session_alive(world):
    procs.scan(sessions=world["sessions"])
    world["ps"] = [l for l in world["ps"] if not l.split()[0] in ("200", "201")]
    world["ps"] = [l.replace("   202    201", "   202      1") for l in world["ps"]]
    world["cwd"][202] = world["cwd"][200]
    assert by_pid(procs.scan(sessions=world["sessions"]))[202].state == "detached"


def test_never_lists_own_ancestors(world, monkeypatch):
    monkeypatch.setattr(procs.os, "getpid", lambda: 202)  # cdp запущено з цієї ж обгортки
    assert 200 not in by_pid(procs.scan(sessions=world["sessions"]))


def test_without_claude_agents_falls_back_to_claude_binaries(world):
    g = by_pid(procs.scan(sessions=[]))[200]
    assert g.state == "active" and g.session.name == "shop"


def test_label_of_unescapes_quotes_and_newlines():
    cmd = ("/bin/zsh -c source /u/.claude/shell-snapshots/snapshot-zsh-1.sh && eval 'perl -e '\"'\"'sleep 1'\"'\"'\\012echo ok'"
           " < /dev/null && pwd -P")
    assert procs.label_of(cmd) == "perl -e 'sleep 1'; echo ok"
    assert procs.label_of("/usr/local/bin/node server.js --port 3") == "node server.js --port 3"


def test_age_text():
    assert procs.age_text(42) == "42 с"
    assert procs.age_text(3 * 3600 + 5 * 60) == "3 год 5 хв"
    assert procs.age_text(2 * 86400 + 3600) == "2 дн 1 год"


def test_stop_kills_whole_subtree_children_first(world, monkeypatch):
    g = by_pid(procs.scan(sessions=world["sessions"]))[200]
    killed, alive = [], {200, 201, 202}

    def kill(pid, sig):
        if sig == 0:
            if pid not in alive:
                raise ProcessLookupError
            return
        killed.append((pid, sig))
        alive.discard(pid)

    monkeypatch.setattr(procs.os, "kill", kill)
    assert procs.stop(g) == 3
    assert [p for p, s in killed if s == signal.SIGTERM][0] != 200  # обгортку — останньою
    assert {p for p, _ in killed} == {200, 201, 202} and all(s == signal.SIGTERM for _, s in killed)


def test_stop_refuses_reused_pid(world, monkeypatch):
    g = by_pid(procs.scan(sessions=world["sessions"]))[300]
    world["ps"] = [l.replace(START, "Thu Dec  3 10:00:00 2026") if l.split()[0] == "300" else l for l in world["ps"]]
    monkeypatch.setattr(procs.os, "kill", lambda *a: pytest.fail("не мав нічого вбивати"))
    with pytest.raises(LookupError):
        procs.stop(g)


def test_cli_plain_and_json(world, monkeypatch, capsys):
    from claude_dispatcher import sessions
    monkeypatch.setattr(sessions, "list_live", lambda: world["sessions"])
    assert main(["procs", "--plain"]) == 0
    out = capsys.readouterr().out
    assert "npm run dev" in out and ":5310" in out and "сесія невідома" in out
    import json
    assert main(["procs", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {d["pid"] for d in data} == {200, 300} and data[0]["state"] == "unknown"


def test_cli_stop_by_pid(world, monkeypatch, capsys):
    from claude_dispatcher import sessions
    monkeypatch.setattr(sessions, "list_live", lambda: world["sessions"])
    stopped = []
    monkeypatch.setattr(procs, "stop", lambda g: stopped.append(g.pid) or 1)
    assert main(["kill", "300"]) == 0
    assert stopped == [300] and "Зупинено" in capsys.readouterr().out
    assert main(["kill", "4242"]) == 1


def test_cli_stop_by_port_and_json_has_human_fields(world, monkeypatch, capsys):
    from claude_dispatcher import sessions
    monkeypatch.setattr(sessions, "list_live", lambda: world["sessions"])
    stopped = []
    monkeypatch.setattr(procs, "stop", lambda g: stopped.append(g.pid) or 3)
    assert main(["kill", ":5310", "--json"]) == 0
    assert stopped == [200]
    import json
    assert json.loads(capsys.readouterr().out) == {"status": "stopped", "pid": 200, "label": "npm run dev -- --port 5310",
                                                   "count": 3}
    main(["procs", "--json"])
    d = json.loads(capsys.readouterr().out)[0]
    assert d["orphaned"] is True and d["state_text"] == "сесія невідома" and d["age"].endswith(("дн", "год", "хв", "с"))


def test_summary_counts_orphaned_procs(world, monkeypatch, capsys):
    from claude_dispatcher import sessions
    monkeypatch.setattr(sessions, "list_live", lambda: world["sessions"])
    monkeypatch.setattr(sessions, "dispatcher_running", lambda: False)
    import json
    assert main(["summary", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["orphaned_procs"] == 1


def test_hub_teaches_dispatcher_about_procs(tmp_env):
    from claude_dispatcher import dispatcher
    hub = dispatcher.ensure_hub()
    text = (hub / "CLAUDE.md").read_text()
    assert "./cdp procs --json" in text and "./cdp kill" in text and "procs --stop" not in text and "«Процеси»" in text
    import json
    allow = json.loads((hub / ".claude" / "settings.json").read_text())["permissions"]["allow"]
    assert "Bash(./cdp procs*)" in allow and "Bash(./cdp kill*)" in allow


def test_procs_is_read_only(world, monkeypatch, capsys):
    """Дозвіл `./cdp procs*` не має давати зупинку: стара форма --stop лише підказує нову команду."""
    monkeypatch.setattr(procs, "stop", lambda g: pytest.fail("procs не має нічого зупиняти"))
    assert main(["procs", "--stop", "300"]) == 2
    assert "cdp kill 300" in capsys.readouterr().out


def test_describes_what_where_and_tree(world):
    gs = by_pid(procs.scan(sessions=world["sessions"]))
    assert gs[200].what == "Node.js · vite (run dev)"
    assert gs[200].tree == "zsh 200 → npm 201 → node (vite) 202"
    assert gs[200].main_command.startswith("node /work/shop/node_modules/.bin/vite")
    assert gs[300].what == "Python · http.server" and gs[300].where == "blog"


@pytest.mark.parametrize("cmd, what", [
    ("node /Users/x/0. Pet-projects/app/node_modules/.bin/vite --port 5310", "Node.js · vite"),
    ("node /a/node_modules/next/dist/bin/next dev", "Node.js · next dev"),
    ("node /a/node_modules/@storybook/cli/bin/index.js", "Node.js · @storybook/cli"),
    ("node server.js", "Node.js · server.js"),
    ("/usr/bin/python3 /a b/manage.py runserver 0:8000", "Python · Django runserver"),
    ("/opt/homebrew/bin/uvicorn app:app --reload", "Python · uvicorn"),
    ("(python3.10)", "Python"),
    ("adb -L tcp:5037 fork-server server", "Android · adb"),
    ("npx -y serve", "Node.js · npx serve"),
    ("/usr/local/bin/my-daemon --x", "my-daemon"),
])
def test_proc_what(cmd, what):
    assert procs._proc_what(cmd) == what


def test_wait_loops_say_what_they_wait_for():
    order = [(1, 0)]
    table = {1: procs.Proc(1, 0, ME, 0, 0.0, 0.0, "zsh")}
    assert procs.describe(order, table, {}, "while [ ! -f /tmp/x/out.png ]; do sleep 5; done")[0] == "shell · чекає на out.png"
    assert procs.describe(order, table, {}, "until [ -s '/tmp/a b/res.json' ]; do sleep 1; done")[0] == "shell · чекає на res.json"
    assert procs.describe(order, table, {}, "for i in 1 2; do echo; done")[0] == "shell · цикл"


def test_where_shows_subfolder_and_worktree(tmp_path):
    root = tmp_path / "shop"
    proj = (root, "shop")
    assert procs.where_of(root, proj) == "shop"
    assert procs.where_of(root / "app", proj) == "shop/app"
    assert procs.where_of(root / "a" / "b" / "c", proj) == "shop/…/b/c"
    assert procs.where_of(root / ".claude" / "worktrees" / "agent-abcdef1234567890", proj) == "shop ⑂ agent-abcdef12"
    assert procs.where_of(root / "app" / ".worktrees" / "feat-x", proj) == "shop/app ⑂ feat-x"


def test_hides_fresh_commands_of_live_sessions_but_not_orphans(world):
    from datetime import datetime
    t = datetime.now()
    now = t.strftime("%a %b ") + f"{t.day:>2}" + t.strftime(" %H:%M:%S %Y")  # формат lstart: «Wed Dec  2 …»
    world["ps"] = [l.replace(START, now) if l.split()[0] in ("200", "300") else l for l in world["ps"]]
    assert set(by_pid(procs.scan(sessions=world["sessions"]))) == {300}

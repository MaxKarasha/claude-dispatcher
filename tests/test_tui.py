import pytest

from claude_dispatcher import catalog, config
from claude_dispatcher.config import Answers
from claude_dispatcher.tui.app import CdpApp, LaunchRequest

from helpers import add_history, make_dir


def _gitrepo(p, url):
    g = p / ".git"
    g.mkdir()
    (g / "HEAD").write_text("ref: refs/heads/main\n")
    (g / "config").write_text(f'[remote "origin"]\n\turl = {url}\n')


@pytest.fixture
def five(tmp_env, tmp_path):
    names = ["shop-api", "landing", "blog", "notes", "infra"]
    paths = []
    for i, n in enumerate(names):
        p = make_dir(tmp_path, n)
        if n in ("shop-api", "landing"):
            _gitrepo(p, f"git@github.com:acme/{n}.git")
        add_history(tmp_env["claude"], p, mtime=1_700_000_000 - i * 100, session=f"s{i}")
        paths.append(p)
    catalog.load()
    return paths


def names_of(app):
    return [c.project.name for c in app.screen.visible_cards()]


async def test_arrows_move_selection(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.screen.columns == 3
        await pilot.press("right", "down", "right")
        assert app.screen.selected == 5 - 1  # 0 → 1 → 4 → 4 (кінець рядка не перескакує)


async def test_search_filters_by_repo(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("slash", "a", "c", "m", "e")
        assert sorted(names_of(app)) == ["landing", "shop-api"]
        await pilot.press("escape")
        assert len(names_of(app)) == 5


async def test_enter_opens_survey_prefilled_from_answers(five):
    config.save_answers(five[0], Answers(session="continue", remote_control=False, where="tab"))
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("enter")
        assert app.screen.answers == Answers(session="continue", remote_control=False, where="tab")


async def test_double_enter_returns_launch_request_here(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("enter", "enter")
    assert app.return_value == LaunchRequest(project_path=five[0], answers=Answers())
    assert config.load_answers(five[0]) == Answers()


async def test_survey_left_right_changes_answer(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("enter", "down", "down", "right")
        assert app.screen.answers.where == "tab"


async def test_survey_skips_questions_not_in_ask(five, tmp_env):
    (tmp_env["config"] / "config.toml").write_text('[survey]\nask = ["where"]\n')
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("enter")
        assert app.screen.questions == ["where"]


async def test_pin_moves_card_first(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("right", "right", "p")
        assert names_of(app)[0] == "blog"
    assert next(e for e in catalog.load() if e.name == "blog").pinned


async def test_rename_updates_card_and_catalog(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("r", *"Магазин", "enter")
        assert names_of(app)[0] == "Магазин"
    assert any(e.name == "Магазин" for e in catalog.load())


async def test_archive_removes_card(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("a", "y")
        assert "shop-api" not in names_of(app)
    assert next(e for e in catalog.load() if e.name == "shop-api").archived


async def test_new_project_adds_card(five, tmp_path):
    target = tmp_path / "idea"
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("n", *str(target), "enter")
        assert "idea" in names_of(app)


async def test_future_project_start_offers_mkdir(five, tmp_path):
    target = tmp_path / "later"
    catalog.add(target, name="later")
    catalog.update(target, pinned=True)
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("enter", "enter", "y")
    assert target.is_dir()
    assert app.return_value.project_path == target


async def test_empty_history_shows_hint(tmp_env):
    app = CdpApp()
    async with app.run_test(size=(120, 40)):
        text = app.screen.query_one("#empty").render().plain
        assert "cdp add" in text


async def test_narrow_terminal_single_column(five):
    app = CdpApp()
    async with app.run_test(size=(50, 40)):
        assert app.screen.columns == 1


async def test_initial_query_single_match_opens_survey(five):
    app = CdpApp(initial_query="landing")
    async with app.run_test(size=(120, 40)):
        assert app.screen.__class__.__name__ == "SurveyScreen"


# ---- екран сесій ----

from datetime import datetime
from pathlib import Path

from claude_dispatcher import sessions as sess_mod
from claude_dispatcher.sessions import LiveSession


def _live(name, kind, short, protected=None):
    return LiveSession(pid=1, short_id=short, session_id=short + "-x", name=name, cwd=Path(f"/w/{name}"), kind=kind,
                       status="idle", started_at=datetime(2026, 12, 2, 8, 12), rss_mb=400.0, project=name,
                       from_phone=kind == "background", protected=protected)


@pytest.fixture
def fake_sessions(five, monkeypatch):
    state = {"list": [_live("shop-api", "background", "378e5faa"), _live("blog", "interactive", "8e04c1ce")],
             "opened": [], "stopped": []}
    monkeypatch.setattr(sess_mod, "list_live", lambda: list(state["list"]))
    monkeypatch.setattr(sess_mod, "open_in_tab", lambda s: state["opened"].append(s.short_id))

    def stop(s):
        state["stopped"].append(s.short_id)
        state["list"] = [x for x in state["list"] if x.short_id != s.short_id]
    monkeypatch.setattr(sess_mod, "stop", stop)
    return state


async def test_tab_switches_screens(fake_sessions):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("tab")
        assert app.screen.__class__.__name__ == "SessionsScreen"
        await pilot.press("tab")
        assert app.screen.__class__.__name__ == "ProjectsScreen"


async def test_enter_on_background_opens_tab(fake_sessions):
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("enter")
        assert fake_sessions["opened"] == ["378e5faa"]


async def test_enter_on_interactive_shows_hint(fake_sessions):
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("down", "enter")
        assert fake_sessions["opened"] == []
        assert "лише перегляд" in app.screen.hint


async def test_x_asks_confirmation_then_stops(fake_sessions):
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("x")
        assert fake_sessions["stopped"] == []
        await pilot.press("y")
        await pilot.pause()
        assert fake_sessions["stopped"] == ["378e5faa"]
        assert app.screen.row_count() == 1


async def test_unavailable_shows_message(five, monkeypatch):
    def boom():
        raise sess_mod.SessionsUnavailable("Команду claude не знайдено в PATH")
    monkeypatch.setattr(sess_mod, "list_live", boom)
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        assert "claude не знайдено" in app.screen.hint


def test_short_path_keeps_tail():
    from claude_dispatcher.tui.projects import short_path
    p = Path.home() / "Documents" / "Developing" / "Git" / "0. My projects" / "english-grammar"
    s = short_path(p, limit=30)
    assert s.endswith("0. My projects/english-grammar") or s.endswith("/english-grammar")
    assert s.startswith("…") and len(s) <= 30


async def test_ukrainian_layout_pin_key(five):
    app = CdpApp()
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("right", "right", "з")
        assert names_of(app)[0] == "blog"


async def test_open_tab_error_does_not_crash_sessions(fake_sessions, monkeypatch):
    def boom(s):
        raise OSError("Warp не запущено")
    monkeypatch.setattr(sess_mod, "open_in_tab", boom)
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("enter")
        assert "Warp не запущено" in app.screen.hint


async def test_survey_fits_narrow_terminal(five):
    app = CdpApp()
    async with app.run_test(size=(50, 30)) as pilot:
        await pilot.press("enter")
        await pilot.pause()
        box = app.screen.query_one("#survey")
        assert box.region.right <= 50


# ---- головне меню ----

from claude_dispatcher import procs as procs_mod

from claude_dispatcher.tui.app import ActionRequest


@pytest.fixture
def home_env(five, monkeypatch):
    monkeypatch.setattr(sess_mod, "list_live", lambda: [_live("shop-api", "background", "378e5faa")])
    monkeypatch.setattr(sess_mod, "dispatcher_running", lambda: False)
    monkeypatch.setattr(procs_mod, "scan", lambda sessions=None: [])
    return five


def home_text(app):
    return " ".join(w.render().plain if hasattr(w.render(), "plain") else str(w.render())
                    for w in app.screen.query("Static"))


async def test_home_lists_all_commands_with_hints(home_env):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause()
        text = home_text(app)
        for cmd in ("cdp p", "cdp sessions", "cdp dispatcher", "cdp add", "cdp list --archived", "cdp edit", "cdp status",
                    "cdp procs"):
            assert cmd in text, cmd
        assert "5 проєктів" in text and "1 жива сесія" in text and "диспетчер не запущено" in text


async def test_home_number_keys_open_screens(home_env):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("2")
        assert app.screen.__class__.__name__ == "SessionsScreen"
        await pilot.press("escape")
        assert app.screen.__class__.__name__ == "HomeScreen"
        await pilot.press("1")
        assert app.screen.__class__.__name__ == "ProjectsScreen"
        await pilot.press("escape")
        assert app.screen.__class__.__name__ == "HomeScreen"


async def test_home_arrows_and_enter(home_env):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("down", "enter")
        assert app.screen.__class__.__name__ == "SessionsScreen"


async def test_home_dispatcher_and_edit_exit_with_action(home_env):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("3")
    assert app.return_value == ActionRequest("dispatcher")
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("6")
    assert app.return_value == ActionRequest("edit")


async def test_home_archive_screen_unarchives(home_env):
    catalog.update(home_env[2], archived=True)
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("5")
        assert app.screen.__class__.__name__ == "ArchiveScreen"
        await pilot.press("enter")
        await pilot.pause()
    assert not next(e for e in catalog.load() if e.name == "blog").archived


async def test_home_status_screen_lists_tickets(home_env):
    from claude_dispatcher import tickets
    tickets.create(project=str(home_env[0]), name="shop-api", session="new", remote_control=True, where="tab",
                   permission_mode=None)
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("7")
        await pilot.pause()
        from textual.widgets import DataTable
        row = app.screen.query_one(DataTable).get_row_at(0)
        assert "shop-api" in " ".join(str(c) for c in row)


async def test_home_ukrainian_layout_quit(home_env):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("й")
    assert app.return_value is None


async def test_dispatcher_mode_home_and_survey(home_env):
    app = CdpApp(start_screen="home", dispatcher_mode=True)
    async with app.run_test(size=(110, 40)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause()
        text = home_text(app)
        assert "Зупинити диспетчер" in text and "у цій вкладці" in text
        await pilot.press("1", "enter")
        assert "where" not in app.screen.questions
        await pilot.press("enter")
    assert app.return_value.answers.where == "tab"


async def test_dispatcher_mode_q_just_closes_menu_and_item_3_stops(home_env):
    app = CdpApp(start_screen="home", dispatcher_mode=True)
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("q")
    assert app.return_value is None
    app = CdpApp(start_screen="home", dispatcher_mode=True)
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.press("3")
    assert app.return_value == ActionRequest("dispatcher")


async def test_x_closes_interactive_after_confirmation(fake_sessions):
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("down", "x")
        assert fake_sessions["stopped"] == []
        await pilot.press("y")
        await pilot.pause()
        assert fake_sessions["stopped"] == ["8e04c1ce"]


async def test_x_on_protected_session_only_explains(fake_sessions):
    fake_sessions["list"].append(_live("hub", "interactive", "70c33efa", protected="це сесія-диспетчер"))
    app = CdpApp(start_screen="sessions")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("down", "down", "x")
        await pilot.pause()
        assert app.screen.__class__.__name__ == "SessionsScreen"
        assert fake_sessions["stopped"] == []
        assert "диспетчер" in app.screen.hint


# ---- процеси ----

def _group(pid, label, state, session=None, ports=()):
    import time
    from claude_dispatcher.procs import ProcGroup, SessionRef
    return ProcGroup(pid=pid, start=time.time() - 7200, label=label, command=label, pids=[pid], cwd=None,
                     project="shop-api", state=state, session=SessionRef("aaaa", session, None) if session else None,
                     ports=list(ports), rss_mb=50.0, cpu=0.0)


@pytest.fixture
def fake_procs(home_env, monkeypatch):
    state = {"list": [_group(300, "python3 -m http.server", "closed", "shop-api", [8000]),
                      _group(200, "npm run dev", "active", "shop-api", [5310])], "stopped": []}
    monkeypatch.setattr(procs_mod, "scan", lambda sessions=None: list(state["list"]))

    def stop(g):
        state["stopped"].append(g.pid)
        state["list"] = [x for x in state["list"] if x.pid != g.pid]
        return 1
    monkeypatch.setattr(procs_mod, "stop", stop)
    return state


async def test_home_8_opens_processes(fake_procs):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("8")
        await pilot.pause()
        assert app.screen.__class__.__name__ == "ProcessesScreen"
        from textual.widgets import DataTable
        row = " ".join(str(c) for c in app.screen.query_one(DataTable).get_row_at(0))
        assert "http.server" in row and "закрита" in row and ":8000" in row and "2 год" in row
        await pilot.press("escape")
        assert app.screen.__class__.__name__ == "HomeScreen"


async def test_home_summary_warns_about_orphans(fake_procs):
    app = CdpApp(start_screen="home")
    async with app.run_test(size=(120, 40)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert "1 процес без сесії" in home_text(app)


async def test_x_stops_process_after_confirmation(fake_procs):
    app = CdpApp(start_screen="procs")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("down", "x")
        assert fake_procs["stopped"] == []
        await pilot.press("y")
        await pilot.pause()
        assert fake_procs["stopped"] == [200]
        assert "Зупинено" in app.screen.hint
        await pilot.press("up")
        await pilot.pause()
        assert "PID 300" in app.screen.hint


async def test_o_without_port_explains(fake_procs, monkeypatch):
    fake_procs["list"] = [_group(400, "sleep 100", "unknown")]
    app = CdpApp(start_screen="procs")
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause()
        await pilot.press("o")
        assert "порту" in app.screen.hint

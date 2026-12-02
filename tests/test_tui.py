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

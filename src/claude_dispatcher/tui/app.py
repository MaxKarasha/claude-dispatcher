"""Застосунок Textual: екрани «Проєкти» й «Сесії»; запуск — після виходу з TUI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from textual.app import App

from ..config import Answers
from .projects import ProjectsScreen


@dataclass(frozen=True)
class LaunchRequest:
    project_path: Path
    answers: Answers


class CdpApp(App[LaunchRequest | None]):
    CSS_PATH = "cdp.tcss"
    TITLE = "cdp"
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, initial_query: str | None = None, start_screen: str = "projects"):
        super().__init__()
        self.initial_query = initial_query
        self.start_screen = start_screen

    def on_mount(self) -> None:
        self.push_screen(ProjectsScreen(self.initial_query))
        if self.start_screen == "sessions":
            self.action_show_sessions()

    def action_show_sessions(self) -> None:
        from .sessions import SessionsScreen

        self.push_screen(SessionsScreen())

    def action_show_projects(self) -> None:
        if len(self.screen_stack) > 2:
            self.pop_screen()
        else:
            self.switch_screen(ProjectsScreen())

    def finish(self, path: Path, answers: Answers) -> None:
        self.exit(LaunchRequest(project_path=path, answers=answers))


def run(initial_query: str | None = None, start_screen: str = "projects") -> int:
    from .. import catalog, config, launch, registry

    try:
        catalog.load()
        config.load()
    except (catalog.CatalogError, config.ConfigError) as e:
        print(f"cdp: {e}")
        return 2
    req = CdpApp(initial_query, start_screen).run()
    if req is None:
        return 0
    project = next((p for p in registry.load(use_cache=False) if p.path == req.project_path), None)
    if project is None:
        print("cdp: проєкт зник із каталогу")
        return 1
    cfg = config.load()
    if req.answers.where == "here":
        launch.exec_here(project, req.answers, permission_mode=cfg.permission_mode)
    print(f"… відкриваю вкладку Warp для «{project.name}»")
    t = launch.start(project, req.answers, permission_mode=cfg.permission_mode)
    if t.status == "started":
        print(f"✔ {project.name}: вкладку відкрито")
        return 0
    if t.status == "in-background":
        print(f"◐ {project.name}: вкладка не відкрилась, сесію запущено у фоні ({t.bg_session_id}). Відкрити: cdp sessions")
        return 0
    print(f"✖ {project.name}: не вдалося — {t.error}")
    return 1

"""Застосунок Textual: екрани «Проєкти» й «Сесії»; запуск — після виходу з TUI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from textual.app import App

from ..config import Answers
from ..i18n import _
from .projects import ProjectsScreen


@dataclass(frozen=True)
class LaunchRequest:
    project_path: Path
    answers: Answers


@dataclass(frozen=True)
class ActionRequest:
    """Дія, яку треба виконати вже після виходу з TUI (диспетчер, редактор)."""

    kind: str


class CdpApp(App[LaunchRequest | None]):
    CSS_PATH = "cdp.tcss"
    TITLE = "cdp"
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, initial_query: str | None = None, start_screen: str = "projects",
                 dispatcher_mode: bool = False, notice: str | None = None):
        super().__init__()
        self.initial_query = initial_query
        self.start_screen = start_screen
        self.dispatcher_mode = dispatcher_mode  # у вкладці працює диспетчер: «тут» заборонено, вихід зупиняє сервер
        self.notice = notice

    def on_mount(self) -> None:
        if self.notice:
            self.notify(self.notice, timeout=8)
        if self.start_screen == "home":
            from .home import HomeScreen

            self.push_screen(HomeScreen())
            return
        if self.start_screen == "procs":
            from .home import HomeScreen

            self.push_screen(HomeScreen())
            self.action_show_procs()
            return
        self.push_screen(ProjectsScreen(self.initial_query))
        if self.start_screen == "sessions":
            self.action_show_sessions()

    def action_open_projects(self) -> None:
        self.push_screen(ProjectsScreen())

    def action_go_home(self) -> None:
        from .home import HomeScreen

        if any(isinstance(s, HomeScreen) for s in self.screen_stack):
            while not isinstance(self.screen, HomeScreen):
                self.pop_screen()
        else:
            self.switch_screen(HomeScreen())

    def request_action(self, kind: str) -> None:
        self.exit(ActionRequest(kind))

    def action_show_sessions(self) -> None:
        from .sessions import SessionsScreen

        self.push_screen(SessionsScreen())

    def action_show_procs(self) -> None:
        from .procs import ProcessesScreen

        self.push_screen(ProcessesScreen())

    def action_show_projects(self) -> None:
        if len(self.screen_stack) >= 2 and isinstance(self.screen_stack[-2], ProjectsScreen):
            self.pop_screen()
        else:
            self.switch_screen(ProjectsScreen())

    def finish(self, path: Path, answers: Answers) -> None:
        if self.dispatcher_mode:
            from dataclasses import replace

            answers = replace(answers, where="tab")
        self.exit(LaunchRequest(project_path=path, answers=answers))

    def action_quit_app(self) -> None:
        self.exit(None)  # у вкладці диспетчера це просто закриває меню — диспетчер працює далі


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
    if isinstance(req, ActionRequest):
        if req.kind == "dispatcher":
            from .. import dispatcher

            dispatcher.run()
        if req.kind == "edit":
            import os
            import shlex
            import subprocess

            editor = os.environ.get("EDITOR")
            return subprocess.call((shlex.split(editor) if editor else ["open", "-t"]) + [str(catalog.catalog_path())])
        return 0
    project = next((p for p in registry.load(use_cache=False) if p.path == req.project_path), None)
    if project is None:
        print("cdp: " + _("проєкт зник із каталогу"))
        return 1
    cfg = config.load()
    if req.answers.where == "here":
        launch.exec_here(project, req.answers, permission_mode=cfg.permission_mode)
    print("… " + _("відкриваю вкладку Warp для «{name}»", name=project.name))
    t = launch.start(project, req.answers, permission_mode=cfg.permission_mode)
    if t.status == "started":
        print("✔ " + _("{name}: вкладку відкрито", name=project.name))
        return 0
    if t.status == "in-background":
        print("◐ " + _("{name}: вкладка не відкрилась, сесію запущено у фоні ({id}). Відкрити: cdp sessions",
                       name=project.name, id=t.bg_session_id))
        return 0
    print("✖ " + _("{name}: не вдалося — {error}", name=project.name, error=t.error))
    return 1


def run_dispatcher_menu() -> int:
    """Меню, відкрите клавішею m у вкладці диспетчера (окремий процес). 0 — закрити меню, 3 — зупинити диспетчер."""
    from .. import catalog, config
    from ..dispatcher import _launch_from_menu

    try:
        catalog.load()
        config.load()
    except (catalog.CatalogError, config.ConfigError) as e:
        print(f"cdp: {e}\n" + _("Натисни Enter…"))
        input()
        return 0
    notice = None
    while True:
        req = CdpApp(start_screen="home", dispatcher_mode=True, notice=notice).run()
        notice = None
        if req is None:
            return 0
        if isinstance(req, ActionRequest) and req.kind == "dispatcher":
            return 3
        if isinstance(req, LaunchRequest):
            notice = _launch_from_menu(req)
        elif isinstance(req, ActionRequest) and req.kind == "edit":
            import os
            import shlex
            import subprocess

            editor = os.environ.get("EDITOR")
            subprocess.call((shlex.split(editor) if editor else ["open", "-t"]) + [str(catalog.catalog_path())])

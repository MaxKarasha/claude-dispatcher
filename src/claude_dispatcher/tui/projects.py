"""Екран проєктів: картки, пошук, швидкі дії з каталогом."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from rich.console import Group
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, VerticalScroll
from textual.screen import Screen
from textual.widgets import Input, Static

from .. import catalog, config, registry
from ..i18n import _
from ..registry import Project
from .survey import ACCENT, ConfirmScreen, PromptScreen, SurveyScreen

CARD_WIDTH = 34


def ago(dt: datetime | None) -> str:
    if dt is None:
        return _("ще не запускався")
    sec = (datetime.now() - dt).total_seconds()
    if sec < 3600:
        return _("{m} хв тому", m=max(1, int(sec // 60)))
    if sec < 86400:
        return _("{h} год тому", h=int(sec // 3600))
    days = int(sec // 86400)
    if days == 1:
        return _("учора")
    return _("{d} дн. тому", d=days) if days < 30 else dt.strftime("%d.%m.%Y")


def short_path(p: Path, limit: int | None = None) -> str:
    """Шлях із `~`; якщо довший за limit — зберігає кінець: «…/Git/0. My projects»."""
    home = str(Path.home())
    s = str(p)
    s = "~" + s[len(home):] if s.startswith(home + "/") else s
    if limit and len(s) > limit:
        s = "…" + s[-(limit - 1):]
    return s


def keys_line(keys: list[tuple[str, str]]) -> Text:
    t = Text()
    for k, label in keys:
        t.append(f" {k} ", style="bold black on #c8ccd4")
        t.append(f" {label}   ", style="#8a8f98")
    return t


class Card(Static):
    def __init__(self, project: Project, name: str):
        super().__init__()
        self.project = project
        self.display_name = name

    def on_mount(self) -> None:
        p = self.project
        title = Text(no_wrap=True, overflow="ellipsis")
        if p.pinned:
            title.append("★ ", style="yellow")
        title.append(self.display_name, style="bold white")
        width = max(10, self.size.width - 4) if self.size.width else 30
        path = Text(short_path(p.path, limit=width), style="#8a8f98", no_wrap=True, overflow="ellipsis")
        if not p.exists:
            repo = Text(_("ще не створено"), style=f"italic {ACCENT}", no_wrap=True)
        elif p.repo:
            repo = Text(p.repo, style="cyan", no_wrap=True, overflow="ellipsis")
        else:
            repo = Text(_("без git"), style="italic #8a8f98", no_wrap=True)
        last = Text(no_wrap=True, overflow="ellipsis")
        if p.branch:
            last.append(f"⎇ {p.branch}", style="green")
            last.append(" · ", style="#8a8f98")
        last.append(ago(p.last_used), style="#8a8f98")
        self.update(Group(title, path, repo, last))


class ProjectsScreen(Screen):
    AUTO_FOCUS = None
    BINDINGS = [
        Binding("left", "move(-1, 0)", show=False),
        Binding("right", "move(1, 0)", show=False),
        Binding("up", "move(0, -1)", show=False),
        Binding("down", "move(0, 1)", show=False),
        Binding("enter", "launch", show=False),
        Binding("slash", "search", show=False),
        Binding("escape", "clear_search", show=False),
        Binding("p", "pin", show=False),
        Binding("r", "rename", show=False),
        Binding("a", "archive", show=False),
        Binding("n", "new", show=False),
        Binding("tab", "sessions", show=False, priority=True),
        Binding("q", "quit", show=False),
        # українська розкладка: ті самі фізичні клавіші
        Binding("з", "pin", show=False),
        Binding("к", "rename", show=False),
        Binding("ф", "archive", show=False),
        Binding("т", "new", show=False),
        Binding("й", "quit", show=False),
    ]

    def __init__(self, initial_query: str | None = None):
        super().__init__()
        self.query_text = initial_query or ""
        self.initial_query = initial_query
        self.projects: list[Project] = []
        self.names: dict[Path, str] = {}
        self.selected = 0
        self.columns = 3

    def compose(self) -> ComposeResult:
        head = Text()
        head.append(" cdp ", style=f"bold black on {ACCENT}")
        head.append("  " + _("Проєкти Claude"), style="bold")
        yield Static(head, id="header")
        search = Input(placeholder=_("пошук: назва, шлях, репозиторій…"), id="search")
        search.can_focus = False
        yield search
        with VerticalScroll(id="cards", can_focus=False):
            yield Grid(id="grid")
        yield Static(id="empty")
        yield Static(keys_line([("←↑↓→", _("вибір")), ("Enter", _("старт")), ("/", _("пошук")), ("Tab", _("сесії")),
                                ("p", _("закріпити")), ("r", _("назва")), ("a", _("архів")), ("n", _("новий")),
                                ("q", _("вийти"))]),
                     id="footer")

    def on_mount(self) -> None:
        self._set_columns(self.size.width or self.app.size.width)
        self.reload()
        if self.query_text:
            search = self.query_one("#search", Input)
            search.value = self.query_text
            search.add_class("visible")
            if len(self.visible_cards()) == 1:
                self.call_after_refresh(self.action_launch)

    def on_resize(self, event) -> None:
        self._set_columns(event.size.width)

    def _set_columns(self, width: int) -> None:
        self.columns = max(1, (width - 2) // CARD_WIDTH)
        self.query_one("#grid", Grid).styles.grid_size_columns = self.columns

    # ---- дані й картки ----

    def reload(self, keep: Path | None = None) -> None:
        self.projects = registry.load()
        self.names = registry.display_names(self.projects)
        self.render_cards(keep)

    def _filtered(self) -> list[Project]:
        q = self.query_text.strip().lower()
        if not q:
            return self.projects
        return [p for p in self.projects
                if q in self.names[p.path].lower() or q in str(p.path).lower() or q in (p.repo or "").lower()]

    def render_cards(self, keep: Path | None = None) -> None:
        grid = self.query_one("#grid", Grid)
        grid.remove_children()
        items = self._filtered()
        grid.mount_all([Card(p, self.names[p.path]) for p in items])
        if keep is not None:
            idx = next((i for i, p in enumerate(items) if p.path == keep), 0)
        else:
            idx = min(self.selected, max(0, len(items) - 1))
        self.selected = idx
        empty = self.query_one("#empty", Static)
        if items:
            empty.remove_class("visible")
        else:
            msg = (_("Нічого не знайдено.") if self.query_text else
                   _("Проєктів ще немає.\nЗапусти claude у потрібній теці або додай проєкт: cdp add <шлях> (або n тут).\n"
                     "Каталог — ~/.config/cdp/projects.toml, поведінка — ~/.config/cdp/config.toml."))
            empty.update(msg)
            empty.add_class("visible")
        self.call_after_refresh(self._highlight)

    def visible_cards(self) -> list[Card]:
        return list(self.query(Card))

    def current(self) -> Project | None:
        items = self._filtered()
        return items[self.selected] if 0 <= self.selected < len(items) else None

    def _highlight(self) -> None:
        for i, c in enumerate(self.visible_cards()):
            c.set_class(i == self.selected, "selected")
            if i == self.selected:
                c.scroll_visible()

    # ---- дії ----

    def action_move(self, dx: int, dy: int) -> None:
        n = len(self._filtered())
        if not n:
            return
        target = self.selected + dx + dy * self.columns
        if dx and target // self.columns != self.selected // self.columns:
            return
        if 0 <= target < n:
            self.selected = target
            self._highlight()

    def action_search(self) -> None:
        s = self.query_one("#search", Input)
        s.add_class("visible")
        s.can_focus = True
        s.focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            self.query_text = event.value
            self.selected = 0
            self.render_cards()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search":
            event.input.can_focus = False
            self.set_focus(None)
            self.action_launch()

    def on_key(self, event) -> None:
        s = self.query_one("#search", Input)
        if s.has_focus and event.key in ("down", "up"):
            s.can_focus = False
            self.set_focus(None)
            event.stop()

    def action_clear_search(self) -> None:
        s = self.query_one("#search", Input)
        if not s.has_class("visible") and not self.query_text:
            self.app.action_go_home()
            return
        s.value = ""
        s.remove_class("visible")
        s.can_focus = False
        self.set_focus(None)
        self.query_text = ""
        self.render_cards()

    def action_pin(self) -> None:
        p = self.current()
        if p:
            catalog.update(p.path, pinned=not p.pinned)
            self.reload(keep=p.path)

    def action_rename(self) -> None:
        p = self.current()
        if not p:
            return

        def done(name: str | None) -> None:
            if name:
                catalog.update(p.path, name=name)
                self.reload(keep=p.path)

        self.app.push_screen(PromptScreen(_("Нова назва для «{name}»", name=p.name), placeholder=p.name), done)

    def action_archive(self) -> None:
        p = self.current()
        if not p:
            return

        def done(yes: bool) -> None:
            if yes:
                catalog.update(p.path, archived=True)
                self.reload()

        self.app.push_screen(ConfirmScreen(_("Сховати «{name}» в архів?\nПовернути: cdp unarchive \"{name}\"", name=p.name)), done)

    def action_new(self) -> None:
        def done(path: str | None) -> None:
            if not path:
                return
            try:
                e = catalog.add(Path(path))
            except ValueError as err:
                self.app.notify(str(err), severity="warning")
                return
            self.reload(keep=e.path)

        self.app.push_screen(PromptScreen(_("Новий проєкт: шлях до теки (можна такої, якої ще немає)"),
                                          placeholder="~/code/new-idea"), done)

    def action_sessions(self) -> None:
        self.app.action_show_sessions()

    def action_quit(self) -> None:
        self.app.action_quit_app()

    def action_launch(self) -> None:
        p = self.current()
        if not p:
            return
        cfg = config.load()
        answers = config.load_answers(p.path) or cfg.defaults
        subtitle = short_path(p.path) + (f" · ⎇ {p.branch}" if p.branch else "")

        def surveyed(ans) -> None:
            if ans is None:
                return
            config.save_answers(p.path, ans)
            if p.exists:
                self.app.finish(p.path, ans)
                return

            def mk(yes: bool) -> None:
                if yes:
                    p.path.mkdir(parents=True, exist_ok=True)
                    self.app.finish(p.path, ans)

            self.app.push_screen(ConfirmScreen(_("Теки ще немає:\n{path}\nСтворити її?", path=short_path(p.path))), mk)

        ask = [q for q in cfg.ask if not (q == "where" and getattr(self.app, "dispatcher_mode", False))]
        self.app.push_screen(SurveyScreen(self.names[p.path], subtitle, answers, ask), surveyed)

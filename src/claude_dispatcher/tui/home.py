"""Головне меню `cdp`: усі дії з клавішами й підказками, плюс архів і запуски за сьогодні."""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Static

from .. import catalog, registry, tickets
from ..i18n import N_, _, plural
from .projects import keys_line, short_path
from .survey import ACCENT, PromptScreen

# (клавіша, назва, підказка, команда напряму, дія)
ITEMS = [
    ("1", N_("Проєкти"), N_("картки, пошук, запуск тут або в новій вкладці Warp"), "cdp p", "projects"),
    ("2", N_("Живі сесії"), N_("що зараз працює; фонову — у вкладку, будь-яку — закрити"), "cdp sessions", "sessions"),
    ("3", N_("Диспетчер для телефона"), N_("одна постійна сесія з кнопками, ≈450 МБ"), "cdp dispatcher", "dispatcher"),
    ("4", N_("Новий проєкт"), N_("додати теку в каталог, зокрема «на майбутнє»"), N_("cdp add <шлях>"), "add"),
    ("5", N_("Архів"), N_("сховані проєкти; Enter — повернути"), "cdp list --archived", "archive"),
    ("6", N_("Редагувати каталог"), N_("projects.toml у редакторі: назви, архів, режими"), "cdp edit", "edit"),
    ("7", N_("Запуски сьогодні"), N_("що запускалось, звідки й чи вдалося"), "cdp status", "status"),
    ("8", N_("Процеси"), N_("сервери й скрипти від сесій; зупинити забуте"), "cdp procs", "procs"),
]


class MenuItem(Static):
    def __init__(self, key: str, title: str, hint: str, command: str):
        super().__init__()
        self.key, self.title, self.hint, self.command = key, title, hint, command

    def paint(self, selected: bool) -> None:
        t = Text(no_wrap=True, overflow="ellipsis")
        t.append(" ❯ " if selected else "   ", style=ACCENT)
        t.append(f" {self.key} ", style=f"bold black on {ACCENT}" if selected else "bold black on #c8ccd4")
        t.append(f"  {self.title:<24}", style="bold white")
        t.append(f"{self.hint:<52}", style="#c8ccd4" if selected else "#8a8f98")
        t.append(f"  {self.command}", style="cyan")
        self.update(t)
        self.set_class(selected, "selected")


class HomeScreen(Screen):
    AUTO_FOCUS = None
    BINDINGS = [
        Binding("up", "move(-1)", show=False),
        Binding("down", "move(1)", show=False),
        Binding("enter", "activate", show=False),
        *[Binding(k, f"pick('{a}')", show=False) for k, _, _, _, a in ITEMS],
        Binding("q", "quit", show=False),
        Binding("й", "quit", show=False),
        Binding("escape", "quit", show=False),
    ]

    def __init__(self):
        super().__init__()
        self.selected = 0

    def compose(self) -> ComposeResult:
        head = Text()
        head.append(" cdp ", style=f"bold black on {ACCENT}")
        head.append("  " + _("Диспетчер сесій Claude Code"), style="bold")
        yield Static(head, id="header")
        yield Static(Text(_("рахую…"), style="#8a8f98"), id="home-summary")
        with Vertical(id="menu"):
            for k, title, hint, cmd, action in ITEMS:
                if action == "dispatcher" and getattr(self.app, "dispatcher_mode", False):
                    title, hint, cmd = N_("Зупинити диспетчер"), N_("закрити меню й зупинити сервер у цій вкладці"), ""
                yield MenuItem(k, _(title), _(hint), _(cmd) if cmd else cmd)
        yield Static(Text(_("Порада: `cdp <частина назви>` — одразу до проєкту, `cdp --help` — усі команди."),
                          style="italic #8a8f98"), id="home-tip")
        yield Static(keys_line([("↑↓", _("вибір")), ("Enter", _("відкрити")), ("1–8", _("одразу")), ("q", _("вийти"))]),
                     id="footer")

    def on_mount(self) -> None:
        self._paint()
        self.run_worker(self._summary, thread=True)

    def on_screen_resume(self) -> None:
        self.run_worker(self._summary, thread=True)

    def _summary(self) -> None:
        from .. import procs, sessions

        parts, ss = [], None
        try:
            parts.append(plural(len(registry.load()), ("проєкт", "проєкти", "проєктів")))
        except Exception:
            pass
        try:
            ss = sessions.list_live()
            bg = sum(s.kind == "background" for s in ss)
            parts.append(plural(len(ss), ("жива сесія", "живі сесії", "живих сесій"))
                         + (" (" + _("{n} у фоні", n=bg) + ")" if bg else ""))
        except Exception:
            parts.append(_("сесії недоступні"))
        try:
            orphaned = sum(g.orphaned for g in procs.scan(sessions=ss or []))
            if orphaned:
                parts.append("⚠ " + plural(orphaned, ("процес", "процеси", "процесів")) + " " + _("без сесії → 8"))
        except Exception:
            pass
        if getattr(self.app, "dispatcher_mode", False):
            parts.append("● " + _("диспетчер працює у цій вкладці"))
        else:
            parts.append(_("диспетчер працює") if sessions.dispatcher_running() else _("диспетчер не запущено"))
        self.app.call_from_thread(self.query_one("#home-summary", Static).update, Text(" · ".join(parts), style="#8a8f98"))

    def _paint(self) -> None:
        for i, item in enumerate(self.query(MenuItem)):
            item.paint(i == self.selected)

    def action_move(self, delta: int) -> None:
        self.selected = (self.selected + delta) % len(ITEMS)
        self._paint()

    def action_activate(self) -> None:
        self.action_pick(ITEMS[self.selected][4])

    def action_pick(self, action: str) -> None:
        self.selected = next(i for i, it in enumerate(ITEMS) if it[4] == action)
        self._paint()
        app = self.app
        if action == "projects":
            app.action_open_projects()
        elif action == "sessions":
            app.action_show_sessions()
        elif action in ("dispatcher", "edit"):
            app.request_action(action)
        elif action == "archive":
            app.push_screen(ArchiveScreen())
        elif action == "status":
            app.push_screen(StatusScreen())
        elif action == "procs":
            app.action_show_procs()
        elif action == "add":
            def done(path: str | None) -> None:
                if not path:
                    return
                try:
                    e = catalog.add(Path(path))
                except ValueError as err:
                    app.notify(str(err), severity="warning")
                    return
                app.notify("✔ " + _("Додано: {name}", name=e.name))
                app.action_open_projects()

            app.push_screen(PromptScreen(_("Новий проєкт: шлях до теки (можна такої, якої ще немає)"),
                                         placeholder="~/code/new-idea"), done)

    def action_quit(self) -> None:
        self.app.action_quit_app()


class _TableScreen(Screen):
    AUTO_FOCUS = None
    TITLE_TEXT = ""
    KEYS: list[tuple[str, str]] = []
    BINDINGS = [Binding("escape", "back", show=False), Binding("q", "back", show=False), Binding("й", "back", show=False)]

    def compose(self) -> ComposeResult:
        head = Text()
        head.append(" cdp ", style=f"bold black on {ACCENT}")
        head.append(f"  {_(self.TITLE_TEXT)}", style="bold")
        yield Static(head, id="header")
        yield DataTable(id="table", cursor_type="row")
        yield Static(id="hint")
        yield Static(keys_line([(k, _(label)) for k, label in self.KEYS]), id="footer")

    def on_mount(self) -> None:
        self.load()
        self.query_one(DataTable).focus()

    def hint(self, text: str) -> None:
        self.query_one("#hint", Static).update(Text(text, style="italic #8a8f98"))

    def action_back(self) -> None:
        self.app.pop_screen()


class ArchiveScreen(_TableScreen):
    TITLE_TEXT = N_("Архів проєктів")
    KEYS = [("↑↓", N_("вибір")), ("Enter", N_("повернути з архіву")), ("Esc", N_("назад"))]

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear(columns=True)
        table.add_columns(_("Проєкт"), _("Шлях"))
        self.items = registry.load(archived=True)
        for p in self.items:
            table.add_row(Text(p.name, style="bold white"), Text(short_path(p.path), style="#8a8f98"))
        self.hint(_("Архів порожній. Сховати проєкт: клавіша a на картці.") if not self.items else
                  _("Архівні проєкти не показуються в картках, але памʼятаються."))

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not self.items:
            return
        p = self.items[min(event.cursor_row, len(self.items) - 1)]
        catalog.update(p.path, archived=False)
        self.app.notify("✔ " + _("«{name}» повернуто з архіву", name=p.name))
        self.load()


class StatusScreen(_TableScreen):
    TITLE_TEXT = N_("Запуски сьогодні")
    KEYS = [("↑↓", N_("вибір")), ("Esc", N_("назад"))]
    LABELS = {"started": N_("✔ запущено"), "in-background": N_("◐ у фоні"), "attached": N_("✔ у вкладці"),
              "failed": N_("✖ не вдалося"), "created": N_("… запускається")}

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear(columns=True)
        table.add_columns(_("Час"), _("Проєкт"), _("Де"), _("Звідки"), _("Стан"), _("Причина"))
        ts = tickets.list_recent(days=1)
        for t in ts:
            table.add_row(t.created_at[11:16], Text(t.name, style="bold white"), t.where,
                          _("телефон") if t.origin == "dispatcher" else _("термінал"),
                          _(self.LABELS[t.status]) if t.status in self.LABELS else t.status,
                          Text(t.error or "", style="#8a8f98"))
        self.hint(_("Сьогодні запусків через cdp не було.") if not ts else
                  _("{n} за добу.", n=plural(len(ts), ("запуск", "запуски", "запусків"))))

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
from .projects import keys_line, short_path
from .survey import ACCENT, PromptScreen

# (клавіша, назва, підказка, команда напряму, дія)
ITEMS = [
    ("1", "Проєкти", "картки, пошук, запуск тут або в новій вкладці Warp", "cdp p", "projects"),
    ("2", "Живі сесії", "що зараз працює; фонову — у вкладку, будь-яку — закрити", "cdp sessions", "sessions"),
    ("3", "Диспетчер для телефона", "одна постійна сесія з кнопками, ≈450 МБ", "cdp dispatcher", "dispatcher"),
    ("4", "Новий проєкт", "додати теку в каталог, зокрема «на майбутнє»", "cdp add <шлях>", "add"),
    ("5", "Архів", "сховані проєкти; Enter — повернути", "cdp list --archived", "archive"),
    ("6", "Редагувати каталог", "projects.toml у редакторі: назви, архів, режими", "cdp edit", "edit"),
    ("7", "Запуски сьогодні", "що запускалось, звідки й чи вдалося", "cdp status", "status"),
    ("8", "Процеси", "сервери й скрипти від сесій; зупинити забуте", "cdp procs", "procs"),
]


def plural(n: int, forms: tuple[str, str, str]) -> str:
    """Українська множина: 1 проєкт, 2 проєкти, 5 проєктів."""
    if n % 10 == 1 and n % 100 != 11:
        w = forms[0]
    elif 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        w = forms[1]
    else:
        w = forms[2]
    return f"{n} {w}"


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
        head.append("  Диспетчер сесій Claude Code", style="bold")
        yield Static(head, id="header")
        yield Static(Text("рахую…", style="#8a8f98"), id="home-summary")
        with Vertical(id="menu"):
            for k, title, hint, cmd, action in ITEMS:
                if action == "dispatcher" and getattr(self.app, "dispatcher_mode", False):
                    title, hint, cmd = "Зупинити диспетчер", "закрити меню й зупинити сервер у цій вкладці", ""
                yield MenuItem(k, title, hint, cmd)
        yield Static(Text("Порада: `cdp <частина назви>` — одразу до проєкту, `cdp --help` — усі команди.",
                          style="italic #8a8f98"), id="home-tip")
        yield Static(keys_line([("↑↓", "вибір"), ("Enter", "відкрити"), ("1–8", "одразу"), ("q", "вийти")]), id="footer")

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
            parts.append(plural(len(ss), ("жива сесія", "живі сесії", "живих сесій")) + (f" ({bg} у фоні)" if bg else ""))
        except Exception:
            parts.append("сесії недоступні")
        try:
            orphaned = sum(g.orphaned for g in procs.scan(sessions=ss or []))
            if orphaned:
                parts.append("⚠ " + plural(orphaned, ("процес", "процеси", "процесів")) + " без сесії → 8")
        except Exception:
            pass
        if getattr(self.app, "dispatcher_mode", False):
            parts.append("● диспетчер працює у цій вкладці")
        else:
            parts.append("диспетчер працює" if sessions.dispatcher_running() else "диспетчер не запущено")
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
                app.notify(f"✔ Додано: {e.name}")
                app.action_open_projects()

            app.push_screen(PromptScreen("Новий проєкт: шлях до теки (можна такої, якої ще немає)",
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
        head.append(f"  {self.TITLE_TEXT}", style="bold")
        yield Static(head, id="header")
        yield DataTable(id="table", cursor_type="row")
        yield Static(id="hint")
        yield Static(keys_line(self.KEYS), id="footer")

    def on_mount(self) -> None:
        self.load()
        self.query_one(DataTable).focus()

    def hint(self, text: str) -> None:
        self.query_one("#hint", Static).update(Text(text, style="italic #8a8f98"))

    def action_back(self) -> None:
        self.app.pop_screen()


class ArchiveScreen(_TableScreen):
    TITLE_TEXT = "Архів проєктів"
    KEYS = [("↑↓", "вибір"), ("Enter", "повернути з архіву"), ("Esc", "назад")]

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear(columns=True)
        table.add_columns("Проєкт", "Шлях")
        self.items = registry.load(archived=True)
        for p in self.items:
            table.add_row(Text(p.name, style="bold white"), Text(short_path(p.path), style="#8a8f98"))
        self.hint("Архів порожній. Сховати проєкт: клавіша a на картці." if not self.items else
                  "Архівні проєкти не показуються в картках, але памʼятаються.")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if not self.items:
            return
        p = self.items[min(event.cursor_row, len(self.items) - 1)]
        catalog.update(p.path, archived=False)
        self.app.notify(f"✔ «{p.name}» повернуто з архіву")
        self.load()


class StatusScreen(_TableScreen):
    TITLE_TEXT = "Запуски сьогодні"
    KEYS = [("↑↓", "вибір"), ("Esc", "назад")]
    LABELS = {"started": "✔ запущено", "in-background": "◐ у фоні", "attached": "✔ у вкладці",
              "failed": "✖ не вдалося", "created": "… запускається"}

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear(columns=True)
        table.add_columns("Час", "Проєкт", "Де", "Звідки", "Стан", "Причина")
        ts = tickets.list_recent(days=1)
        for t in ts:
            table.add_row(t.created_at[11:16], Text(t.name, style="bold white"), t.where,
                          "телефон" if t.origin == "dispatcher" else "термінал",
                          self.LABELS.get(t.status, t.status), Text(t.error or "", style="#8a8f98"))
        self.hint("Сьогодні запусків через cdp не було." if not ts else f"{plural(len(ts), ('запуск', 'запуски', 'запусків'))} за добу.")

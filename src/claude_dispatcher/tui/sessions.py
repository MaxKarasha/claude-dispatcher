"""Екран живих сесій: фонову можна відкрити у вкладці Warp, будь-яку — закрити."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import DataTable, Static

from .. import sessions as sess
from ..i18n import _
from .projects import keys_line
from .survey import ACCENT, ConfirmScreen


class SessionsScreen(Screen):
    BINDINGS = [
        Binding("x", "stop", show=False),
        Binding("r", "refresh", show=False),
        Binding("tab", "projects", show=False, priority=True),
        Binding("q", "quit", show=False),
        Binding("escape", "home", show=False),
        Binding("ч", "stop", show=False),
        Binding("к", "refresh", show=False),
        Binding("й", "quit", show=False),
    ]

    def __init__(self):
        super().__init__()
        self.items: list[sess.LiveSession] = []
        self.hint = ""

    def compose(self) -> ComposeResult:
        head = Text()
        head.append(" cdp ", style=f"bold black on {ACCENT}")
        head.append("  " + _("Сесії Claude"), style="bold")
        yield Static(head, id="header")
        yield Static(id="summary")
        table = DataTable(id="sessions", cursor_type="row", zebra_stripes=False)
        table.add_columns(_("Проєкт"), _("Гілка"), _("Де"), _("Статус"), _("Старт"), _("Памʼять"), "")
        yield table
        yield Static(id="hint")
        yield Static(keys_line([("↑↓", _("вибір")), ("Enter", _("відкрити у вкладці")), ("x", _("закрити")),
                                ("r", _("оновити")), ("Tab", _("проєкти")), ("q", _("вийти"))]), id="footer")

    def on_mount(self) -> None:
        self.load()
        self.query_one(DataTable).focus()

    def _set_hint(self, text: str) -> None:
        self.hint = text
        self.query_one("#hint", Static).update(Text(text, style="italic #8a8f98"))

    def row_count(self) -> int:
        return self.query_one(DataTable).row_count

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear()
        try:
            self.items = sess.list_live()
        except sess.SessionsUnavailable as e:
            self.items = []
            self._set_hint(str(e))
            self.query_one("#summary", Static).update("")
            return
        branches = self._branches()
        for s in self.items:
            bg = s.kind == "background"
            table.add_row(
                Text(s.project or s.name, style="bold white"),
                Text(f"⎇ {branches[s.cwd]}" if branches.get(s.cwd) else "", style="green"),
                Text("● " + _("фон") if bg else "▣ " + _("вкладка"), style=f"bold {ACCENT}" if bg else "#8a8f98"),
                Text(s.status, style="yellow" if s.status == "busy" else "#8a8f98"),
                Text(s.started_at.strftime("%d.%m %H:%M"), style="#8a8f98"),
                Text(_("{mb:.0f} МБ", mb=s.rss_mb) if s.rss_mb else "—"),
                Text(_("з телефона") if s.from_phone else "", style="italic #8a8f98"),
                key=s.short_id,
            )
        total = sum(s.rss_mb or 0 for s in self.items) / 1024
        n_bg = sum(s.kind == "background" for s in self.items)
        self.query_one("#summary", Static).update(
            Text(_("{n} живі · {bg} у фоні · {gb:.1f} ГБ", n=len(self.items), bg=n_bg, gb=total), style="#8a8f98"))
        self._set_hint(_("Немає живих сесій Claude.") if not self.items else
                       _("Enter — фонову відкрити у вкладці Warp. x — закрити сесію (розмова збережеться)."))

    def _branches(self) -> dict:
        try:
            from .. import gitinfo
            return {s.cwd: gitinfo.read(s.cwd)[1] for s in self.items}
        except Exception:
            return {}

    def current(self) -> sess.LiveSession | None:
        table = self.query_one(DataTable)
        if not self.items or table.cursor_row is None:
            return None
        return self.items[min(table.cursor_row, len(self.items) - 1)]

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        s = self.current()
        if s is None:
            return
        if s.kind != "background":
            self._set_hint(_("«{name}» уже у вкладці чи вікні — лише перегляд.", name=s.project or s.name))
            return
        try:
            sess.open_in_tab(s)
        except Exception as e:  # Warp не запущено, open упав тощо — не валимо TUI
            self._set_hint("✖ " + _("Не вдалося відкрити вкладку: {error}", error=e))
            return
        self._set_hint("✔ " + _("«{name}» відкрито у новій вкладці Warp.", name=s.project or s.name))

    def action_stop(self) -> None:
        s = self.current()
        if s is None:
            return
        name = s.project or s.name
        if s.protected:
            self._set_hint(_("«{name}» не закриваю: {reason}.", name=name, reason=s.protected))
            return

        def done(yes: bool) -> None:
            if yes:
                try:
                    sess.stop(s)
                except Exception as e:
                    self._set_hint("✖ " + _("Не вдалося закрити: {error}", error=e))
                    return
                self.load()
                self._set_hint("✔ " + _("«{name}» закрито, розмова збережена.", name=name))

        where = _("фонову сесію") if s.kind == "background" else _("сесію у вкладці")
        self.app.push_screen(ConfirmScreen(_("Закрити {where} «{name}»?\nРозмова збережеться — потім «Продовжити останню».",
                                             where=where, name=name)), done)

    def action_refresh(self) -> None:
        self.load()

    def action_projects(self) -> None:
        self.app.action_show_projects()

    def action_quit(self) -> None:
        self.app.action_quit_app()

    def action_home(self) -> None:
        self.app.action_go_home()

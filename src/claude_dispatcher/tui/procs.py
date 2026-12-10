"""Екран «Процеси»: сервери й скрипти, які запустили сесії Claude, — скільки живуть, чия сесія, зупинити."""

from __future__ import annotations

import subprocess

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import DataTable, Static

from .. import procs
from .projects import keys_line, short_path
from .survey import ACCENT, ConfirmScreen

STATE_CELL = {
    "active": ("● активна", "green"),
    "detached": ("◐ активна", "yellow"),
    "closed": ("○ закрита", f"bold {ACCENT}"),
    "unknown": ("○ невідома", f"bold {ACCENT}"),
}


LABEL_W = 44  # довга команда інакше розтягує колонку й виштовхує решту за екран; повна — у підказці знизу


class ProcessesScreen(Screen):
    AUTO_FOCUS = None
    BINDINGS = [
        Binding("x", "stop", show=False),
        Binding("o", "open_port", show=False),
        Binding("r", "refresh", show=False),
        Binding("escape", "back", show=False),
        Binding("q", "quit", show=False),
        Binding("ч", "stop", show=False),
        Binding("щ", "open_port", show=False),
        Binding("к", "refresh", show=False),
        Binding("й", "quit", show=False),
    ]

    def __init__(self):
        super().__init__()
        self.items: list[procs.ProcGroup] = []
        self.hint = ""
        self.notice: str | None = None  # результат дії: показуємо замість деталей рядка, доки курсор не зрушить

    def compose(self) -> ComposeResult:
        head = Text()
        head.append(" cdp ", style=f"bold black on {ACCENT}")
        head.append("  Процеси від сесій Claude", style="bold")
        yield Static(head, id="header")
        yield Static(id="summary")
        table = DataTable(id="table", cursor_type="row")
        table.add_columns("Процес", "Проєкт", "Сесія", "Порти", "Живе", "Памʼять", "CPU")
        yield table
        yield Static(id="hint")
        yield Static(keys_line([("↑↓", "вибір"), ("x", "зупинити"), ("o", "відкрити порт"), ("r", "оновити"),
                                ("Esc", "назад"), ("q", "вийти")]), id="footer")

    def on_mount(self) -> None:
        self.load()
        self.query_one(DataTable).focus()

    def _set_hint(self, text: str) -> None:
        self.hint = text
        self.query_one("#hint", Static).update(Text(text, style="italic #8a8f98"))

    def load(self) -> None:
        table = self.query_one(DataTable)
        table.clear()
        try:
            self.items = procs.scan()
        except Exception as e:  # ps/lsof зламались — не валимо TUI
            self.items = []
            self._set_hint(f"✖ Не вдалося прочитати процеси: {e}")
            return
        for g in self.items:
            state, style = STATE_CELL.get(g.state, (g.state, "#8a8f98"))
            who = f"{state} · {g.session.name}" if g.session and g.session.name != g.project else state
            table.add_row(
                Text(g.label if len(g.label) <= LABEL_W else g.label[:LABEL_W - 1] + "…", style="bold white"),
                Text(g.project or (short_path(g.cwd) if g.cwd else "—"), style="#c8ccd4"),
                Text(who, style=style),
                Text(" ".join(f":{p}" for p in g.ports), style="cyan"),
                Text(procs.age_text(g.age_s), style=f"bold {ACCENT}" if g.orphaned and g.age_s > 3600 else "#c8ccd4"),
                Text(f"{g.rss_mb:.0f} МБ"),
                Text(f"{g.cpu:.0f}%" if g.cpu >= 1 else "—", style="yellow" if g.cpu >= 20 else "#8a8f98"),
                key=f"{g.pid}:{int(g.start)}",
            )
        orphaned = sum(g.orphaned for g in self.items)
        total = sum(g.rss_mb for g in self.items)
        parts = [f"{len(self.items)} процесів", f"{orphaned} без живої сесії", f"{total:.0f} МБ"]
        self.query_one("#summary", Static).update(Text(" · ".join(parts), style="#8a8f98"))
        if not self.items:
            self._set_hint("Жодна сесія Claude зараз нічого не тримає запущеним.")
        else:
            self._show_current()

    def current(self) -> procs.ProcGroup | None:
        table = self.query_one(DataTable)
        if not self.items or table.cursor_row is None:
            return None
        return self.items[min(table.cursor_row, len(self.items) - 1)]

    def _show_current(self) -> None:
        if self.notice:
            self._set_hint(self.notice)
            return
        g = self.current()
        if g is None:
            return
        where = short_path(g.cwd) if g.cwd else "тека невідома"
        extra = f" · ще {len(g.pids) - 1} дочірніх" if len(g.pids) > 1 else ""
        self._set_hint(f"PID {g.pid}{extra} · {procs.STATE_TEXT.get(g.state, g.state)} · {where}\n{g.label}")

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self._show_current()

    def on_key(self, event) -> None:
        if self.notice and event.key in ("up", "down", "pageup", "pagedown", "home", "end"):
            self.notice = None
            self.call_after_refresh(self._show_current)

    def action_stop(self) -> None:
        g = self.current()
        if g is None:
            return

        def done(yes: bool) -> None:
            if not yes:
                return
            try:
                n = procs.stop(g)
            except Exception as e:
                self._set_hint(f"✖ Не вдалося зупинити: {e}")
                return
            self.notice = f"✔ Зупинено «{g.label[:50]}»" + (f" і {n - 1} дочірніх" if n > 1 else "") + "."
            self.load()

        note = ("Сесія ще активна — якщо Claude чекає на цей процес, він побачить, що той завершився."
                if g.state in ("active", "detached") else "Сесії вже немає — процес просто висить.")
        self.app.push_screen(ConfirmScreen(f"Зупинити «{g.label[:60]}» (PID {g.pid})?\n{note}"), done)

    def action_open_port(self) -> None:
        g = self.current()
        if g is None or not g.ports:
            self._set_hint("Цей процес не слухає жодного порту.")
            return
        url = f"http://localhost:{g.ports[0]}"
        try:
            subprocess.run(["open", url], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            self._set_hint(f"✖ Не вдалося відкрити {url}: {e}")
            return
        self._set_hint(f"✔ Відкрито {url} у браузері.")

    def action_refresh(self) -> None:
        self.load()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.action_quit_app()

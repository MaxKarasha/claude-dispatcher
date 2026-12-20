"""Екран «Процеси»: сервери й скрипти, які запустили сесії Claude, — скільки живуть, чия сесія, зупинити."""

from __future__ import annotations

import subprocess
from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import DataTable, Static

from .. import procs
from ..i18n import N_, _, plural
from .projects import keys_line, short_path
from .survey import ACCENT, ConfirmScreen

STATE_CELL = {
    "active": (N_("● активна"), "green"),
    "detached": (N_("◐ активна"), "yellow"),
    "closed": (N_("○ закрита"), f"bold {ACCENT}"),
    "unknown": (N_("○ невідома"), f"bold {ACCENT}"),
}


def cut(s: str, n: int) -> str:
    return s if len(s) <= n else s[:max(1, n - 1)] + "…"


def flex_widths(total: int, fixed: int, columns: int) -> tuple[int, int, int]:
    """Ширини «Що», «Команда», «Де» так, щоб уся таблиця влізла в екран (решта колонок — за вмістом).

    Довге значення інакше розтягує колонку й виштовхує решту за край; повністю воно є в деталях під таблицею.
    """
    free = max(36, total - fixed - 2 * columns - 2)
    what = max(12, free * 36 // 100)
    label = max(10, free * 34 // 100)
    return what, label, max(10, free - what - label)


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
        head.append("  " + _("Процеси від сесій Claude"), style="bold")
        yield Static(head, id="header")
        yield Static(id="summary")
        table = DataTable(id="table", cursor_type="row")
        table.add_columns(_("Що"), _("Команда"), _("Де"), _("Сесія"), _("Порти"), _("Живе"), _("Памʼять"), "CPU")
        yield table
        yield Static(id="detail")
        yield Static(keys_line([("↑↓", _("вибір")), ("x", _("зупинити")), ("o", _("відкрити порт")), ("r", _("оновити")),
                                ("Esc", _("назад")), ("q", _("вийти"))]), id="footer")

    def on_mount(self) -> None:
        self.load()
        self.query_one(DataTable).focus()

    def _set_hint(self, text: str) -> None:
        self.hint = text
        # Кожен рядок деталей — в один рядок екрана: довге обрізаємо «…», а не переносимо.
        width = max(20, (self.size.width or self.app.size.width) - 2)
        lines = [cut(line, width) for line in text.split("\n")]
        self.query_one("#detail", Static).update(Text("\n".join(lines), style="italic #8a8f98"))

    def load(self) -> None:
        try:
            self.items = procs.scan()
        except Exception as e:  # ps/lsof зламались — не валимо TUI
            self.items = []
            self.query_one(DataTable).clear()
            self._set_hint("✖ " + _("Не вдалося прочитати процеси: {error}", error=e))
            return
        self.render_rows()

    def on_resize(self, event) -> None:
        if self.items:
            self.render_rows()

    def render_rows(self) -> None:
        table = self.query_one(DataTable)
        row = table.cursor_row
        table.clear()
        cells = []
        for g in self.items:
            state, style = STATE_CELL.get(g.state, (g.state, "#8a8f98"))
            state = _(state)
            who = f"{state} · {g.session.name}" if g.session and g.session.name != g.project else state
            cells.append((g, cut(who, 24), style, " ".join(f":{p}" for p in g.ports), procs.age_text(g.age_s),
                          _("{mb:.0f} МБ", mb=g.rss_mb), f"{g.cpu:.0f}%" if g.cpu >= 1 else "—"))
        heads = (_("Сесія"), _("Порти"), _("Живе"), _("Памʼять"), "CPU")
        fixed = sum(max([len(h)] + [len(c[i]) for c in cells]) for h, i in zip(heads, (1, 3, 4, 5, 6)))
        what_w, label_w, where_w = flex_widths(self.size.width or self.app.size.width, fixed, 8)
        for g, who, style, ports, age, mem, cpu in cells:
            table.add_row(
                Text(cut(g.what or "—", what_w), style="bold white"),
                Text(cut(g.label, label_w), style="#c8ccd4"),
                Text(cut(g.where or g.project or "—", where_w), style="#c8ccd4"),
                Text(who, style=style),
                Text(ports, style="cyan"),
                Text(age, style=f"bold {ACCENT}" if g.orphaned and g.age_s > 3600 else "#c8ccd4"),
                Text(mem),
                Text(cpu, style="yellow" if g.cpu >= 20 else "#8a8f98"),
                key=f"{g.pid}:{int(g.start)}",
            )
        if row and self.items:
            table.move_cursor(row=min(row, len(self.items) - 1))
        orphaned = sum(g.orphaned for g in self.items)
        total = sum(g.rss_mb for g in self.items)
        parts = [plural(len(self.items), ("процес", "процеси", "процесів")), _("{n} без живої сесії", n=orphaned),
                 _("{mb:.0f} МБ", mb=total)]
        self.query_one("#summary", Static).update(Text(" · ".join(parts), style="#8a8f98"))
        if not self.items:
            self._set_hint(_("Жодна сесія Claude зараз нічого не тримає запущеним."))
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
        from datetime import datetime

        who = procs.state_text(g.state)
        if g.session:
            who += " " + _("«{name}»", name=g.session.name) + f" ({g.session.short_id})"
        started = datetime.fromtimestamp(g.start).strftime("%d.%m %H:%M")
        n = len(g.pids)
        head = (f"PID {g.pid} · {g.what} · {who} · " + _("старт {started}", started=started) + " · "
                + plural(n, ("процес", "процеси", "процесів"))
                + " · " + _("{mb:.0f} МБ", mb=g.rss_mb) + (f" · http://localhost:{g.ports[0]}" if g.ports else ""))
        cwd = short_path(g.cwd) if g.cwd else _("тека невідома")
        home = str(Path.home())
        main = g.main_command.replace(home + "/", "~/")
        self._set_hint(f"{head}\n" + _("дерево: {tree}", tree=g.tree or g.pid) + f"\n{cwd} $ {main}")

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
                self._set_hint("✖ " + _("Не вдалося зупинити: {error}", error=e))
                return
            self.notice = ("✔ " + _("Зупинено «{label}»", label=g.label[:50])
                           + (" " + _("і {children}", children=plural(n - 1, ("дочірній", "дочірні", "дочірніх")))
                              if n > 1 else "") + ".")
            self.load()

        note = (_("Сесія ще активна — якщо Claude чекає на цей процес, він побачить, що той завершився.")
                if g.state in ("active", "detached") else _("Сесії вже немає — процес просто висить."))
        self.app.push_screen(ConfirmScreen(_("Зупинити «{label}» (PID {pid})?", label=g.label[:60], pid=g.pid)
                                           + f"\n{note}"), done)

    def action_open_port(self) -> None:
        g = self.current()
        if g is None or not g.ports:
            self._set_hint(_("Цей процес не слухає жодного порту."))
            return
        url = f"http://localhost:{g.ports[0]}"
        try:
            subprocess.run(["open", url], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            self._set_hint("✖ " + _("Не вдалося відкрити {url}: {error}", url=url, error=e))
            return
        self._set_hint("✔ " + _("Відкрито {url} у браузері.", url=url))

    def action_refresh(self) -> None:
        self.load()

    def action_back(self) -> None:
        self.app.pop_screen()

    def action_quit(self) -> None:
        self.app.action_quit_app()

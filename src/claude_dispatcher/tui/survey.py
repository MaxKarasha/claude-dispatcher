"""Опитувальник перед стартом і прості модальні вікна (текст, так/ні)."""

from __future__ import annotations

from dataclasses import replace

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from ..config import Answers
from ..i18n import N_, _

ACCENT = "#d97757"

OPTIONS = {
    "session": [("new", N_("нова")), ("continue", N_("продовжити останню"))],
    "remote_control": [(True, N_("з Remote Control")), (False, N_("лише локально"))],
    "where": [("here", N_("тут")), ("tab", N_("нова вкладка Warp"))],
}
LABELS = {"session": N_("Сесія:"), "remote_control": N_("Телефон:"), "where": N_("Де:")}


class SurveyScreen(ModalScreen[Answers | None]):
    BINDINGS = [
        Binding("up", "row(-1)", "питання", show=False),
        Binding("down", "row(1)", "питання", show=False),
        Binding("left", "choose(-1)", "відповідь", show=False),
        Binding("right", "choose(1)", "відповідь", show=False),
        Binding("enter", "submit", "старт", show=False),
        Binding("escape", "cancel", "назад", show=False),
    ]

    def __init__(self, title: str, subtitle: str, answers: Answers, questions: list[str]):
        super().__init__()
        self.title_text = title
        self.subtitle = subtitle
        self.answers = answers
        self.questions = [q for q in questions if q in OPTIONS]
        self.row = 0

    def compose(self) -> ComposeResult:
        with Vertical(id="survey"):
            yield Static(id="survey-body")

    def on_mount(self) -> None:
        self._draw()

    def _draw(self) -> None:
        t = Text()
        t.append(self.title_text, style="bold white")
        t.append(f"   {self.subtitle}\n\n", style="#8a8f98")
        narrow = self.app.size.width < 70
        pad = 14 if narrow else 22
        for i, q in enumerate(self.questions):
            current = getattr(self.answers, q)
            t.append("❯ " if i == self.row else "  ", style=ACCENT)
            t.append(f"{_(LABELS[q]):<10}", style="bold")
            if narrow:
                t.append("\n    ")
            for value, label in OPTIONS[q]:
                on = value == current
                t.append("● " if on else "○ ", style=ACCENT if on else "#6b7079")
                t.append(f"{_(label):<{pad}}", style="white" if on else "#6b7079")
            t.append("\n")
        if not self.questions:
            t.append(_("Питань немає — Enter, щоб стартувати.") + "\n", style="#8a8f98")
        t.append("\n" + _("↑↓ питання · ←→ відповідь · Enter старт · Esc назад"), style="italic #8a8f98")
        self.query_one("#survey-body", Static).update(t)

    def action_row(self, delta: int) -> None:
        if self.questions:
            self.row = (self.row + delta) % len(self.questions)
            self._draw()

    def action_choose(self, delta: int) -> None:
        if not self.questions:
            return
        q = self.questions[self.row]
        values = [v for v, _ in OPTIONS[q]]
        i = values.index(getattr(self.answers, q))
        self.answers = replace(self.answers, **{q: values[(i + delta) % len(values)]})
        self._draw()

    def action_submit(self) -> None:
        self.dismiss(self.answers)

    def action_cancel(self) -> None:
        self.dismiss(None)


class PromptScreen(ModalScreen[str | None]):
    BINDINGS = [Binding("escape", "cancel", "назад", show=False)]

    def __init__(self, title: str, placeholder: str = "", value: str = ""):
        super().__init__()
        self.title_text = title
        self.placeholder = placeholder
        self.value = value

    def compose(self) -> ComposeResult:
        with Vertical(id="prompt"):
            yield Static(Text(self.title_text, style="bold"))
            yield Input(value=self.value, placeholder=self.placeholder)
            yield Static(Text(_("Enter — зберегти · Esc — скасувати"), style="italic #8a8f98"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [
        Binding("y", "answer(True)", "так", show=False),
        Binding("н", "answer(True)", "так", show=False),
        Binding("n", "answer(False)", "ні", show=False),
        Binding("escape", "answer(False)", "ні", show=False),
    ]

    def __init__(self, question: str):
        super().__init__()
        self.question = question

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm"):
            yield Static(Text(self.question, style="bold"))
            yield Static(Text("\n" + _("y — так · n / Esc — ні"), style="italic #8a8f98"))

    def action_answer(self, yes: bool) -> None:
        self.dismiss(yes)

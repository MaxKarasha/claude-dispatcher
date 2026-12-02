"""Макети екранів cdp на вигаданих даних.

Запуск:  uv run --with rich docs/images/_src/mockups.py
Результат: SVG у docs/images/. Це макети до реалізації — після неї їх
замінять справжні знімки екрана.
"""

import io
from pathlib import Path

from rich.align import Align
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.terminal_theme import TerminalTheme

OUT = Path(__file__).resolve().parent.parent
WIDTH = 100

THEME = TerminalTheme(
    (22, 24, 29),
    (220, 223, 228),
    [
        (40, 42, 54), (240, 113, 120), (139, 213, 141), (229, 192, 123),
        (97, 175, 239), (198, 120, 221), (86, 182, 194), (171, 178, 191),
        (92, 99, 112), (240, 113, 120), (139, 213, 141), (229, 192, 123),
        (97, 175, 239), (198, 120, 221), (86, 182, 194), (255, 255, 255),
    ],
)

ACCENT = "#d97757"

PROJECTS = [
    dict(name="Диспетчер", pin=True, path="~/.config/cdp/hub", repo=None, branch=None, ago="сьогодні 08:10"),
    dict(name="shop-api", pin=True, path="~/code/shop-api", repo="github.com/acme/shop-api", branch="main", ago="12 хв тому"),
    dict(name="mobile-app", pin=False, path="~/code/mobile-app", repo="gitlab.example.com/team/mobile", branch="feature/push", ago="учора"),
    dict(name="blog", pin=False, path="~/code/blog", repo="github.com/olena/blog", branch="main", ago="3 дні тому"),
    dict(name="notes", pin=False, path="~/Documents/Obsidian/notes", repo=None, branch=None, ago="5 днів тому"),
    dict(name="infra", pin=False, path="~/work/infra", repo="gitlab.example.com/ops/infra", branch="develop", ago="тиждень тому"),
    dict(name="landing", pin=False, path="~/code/landing", repo="github.com/acme/landing", branch="redesign", ago="2 тижні тому"),
    dict(name="family-video", pin=False, path="~/Movies/family-2026", repo=None, branch=None, ago="місяць тому"),
]


def card(p, selected=False, badge=None):
    title = Text()
    if p["pin"]:
        title.append("★ ", style="yellow")
    title.append(p["name"], style="bold white")
    if badge:
        title.append(f"  {badge}", style=f"bold {ACCENT}")
    path = Text(p["path"], style="bright_black", no_wrap=True, overflow="ellipsis")
    repo = Text(p["repo"] or "без git", style="cyan" if p["repo"] else "bright_black italic",
                no_wrap=True, overflow="ellipsis")
    last = Text(no_wrap=True, overflow="ellipsis")
    if p["branch"]:
        last.append("⎇ " + p["branch"], style="green")
        last.append(" · ", style="bright_black")
    last.append(p["ago"], style="bright_black")
    return Panel(
        Group(title, path, repo, last),
        border_style=f"bold {ACCENT}" if selected else "bright_black",
        padding=(0, 1),
        height=6,
    )


def grid(projects, selected_name=None, badges=None):
    badges = badges or {}
    t = Table.grid(expand=True, padding=(0, 1))
    for _ in range(3):
        t.add_column(ratio=1)
    row = []
    for p in projects:
        row.append(card(p, p["name"] == selected_name, badges.get(p["name"])))
        if len(row) == 3:
            t.add_row(*row)
            row = []
    if row:
        row += [""] * (3 - len(row))
        t.add_row(*row)
    return t


def header(search=None):
    h = Table.grid(expand=True)
    h.add_column()
    h.add_column(justify="right")
    left = Text()
    left.append(" cdp ", style=f"bold black on {ACCENT}")
    left.append("  Проєкти Claude", style="bold")
    right = Text()
    if search is None:
        right.append("/ пошук", style="bright_black")
    else:
        right.append("пошук: ", style="bright_black")
        right.append(search, style="bold white")
        right.append("▏", style=ACCENT)
    h.add_row(left, right)
    return h


def footer(keys):
    t = Text()
    for k, label in keys:
        t.append(f" {k} ", style="bold black on white")
        t.append(f" {label}   ", style="bright_black")
    return t


def save(name, *renderables, title="cdp"):
    c = Console(record=True, width=WIDTH, force_terminal=True, color_system="truecolor", file=io.StringIO())
    for r in renderables:
        c.print(r)
    c.save_svg(str(OUT / f"{name}.svg"), title=title, theme=THEME)
    print("✔", name)


KEYS_GRID = [("←↑↓→", "вибір"), ("Enter", "старт"), ("/", "пошук"), ("Tab", "сесії"), ("p", "закріпити"), ("r", "назва"), ("a", "архів"), ("n", "новий"), ("q", "вийти")]

# 1. Головний екран
save(
    "01-grid",
    header(), "",
    grid(PROJECTS, selected_name="mobile-app"), "",
    footer(KEYS_GRID),
    title="cdp — ~/",
)

# 2. Пошук
found = [p for p in PROJECTS if p["repo"] and "acme" in p["repo"]]
save(
    "02-search",
    header("acme"), "",
    Text(" 2 з 8 · шукаю в назві, шляху й репозиторії", style="bright_black"), "",
    grid(found, selected_name="landing"), "",
    footer([("↑↓", "вибір"), ("Enter", "старт"), ("Esc", "скинути пошук")]),
    title="cdp — ~/",
)


# 3. Опитувальник
def choice(label, options, active):
    t = Text()
    t.append(f"{label:<10}", style="bold")
    for i, o in enumerate(options):
        on = i == active
        t.append("● " if on else "○ ", style=ACCENT if on else "bright_black")
        t.append(f"{o:<22}", style="white" if on else "bright_black")
    return t


p = PROJECTS[2]
survey = Panel(
    Group(
        Text.assemble(("mobile-app", "bold white"), ("   ~/code/mobile-app · ⎇ feature/push", "bright_black")),
        "",
        choice("Сесія:", ["нова", "продовжити останню"], 0),
        choice("Телефон:", ["з Remote Control", "лише локально"], 0),
        choice("Де:", ["тут", "нова вкладка Warp"], 1),
        "",
        Text("Обрано як минулого разу для цього проєкту. Enter — старт.", style="bright_black italic"),
    ),
    title="Запуск", title_align="left", border_style=f"bold {ACCENT}", padding=(1, 2), width=78,
)
save(
    "03-survey",
    header(), "",
    Align.center(survey), "",
    footer([("↑↓", "питання"), ("←→", "відповідь"), ("Enter", "старт"), ("Esc", "назад")]),
    title="cdp — ~/",
)

# 4. Живі сесії
def sessions_table(selected):
    rows = [
        ("shop-api", "⎇ main", "фон", "чекає", "13:47", "412 МБ", True, "📱"),
        ("infra", "⎇ develop", "фон", "працює", "14:02", "388 МБ", True, "📱"),
        ("mobile-app", "⎇ feature/push", "вкладка", "працює", "08:12", "456 МБ", False, "📱"),
        ("blog", "⎇ main", "вкладка", "чекає", "вчора", "602 МБ", False, ""),
    ]
    t = Table(expand=True, box=None, padding=(0, 1), header_style="bright_black")
    for col, j in [("", "left"), ("Проєкт", "left"), ("Гілка", "left"), ("Де", "left"), ("Статус", "left"), ("Старт", "right"), ("Памʼять", "right"), ("", "left")]:
        t.add_column(col, justify=j)
    for i, (name, br, where, st, at, mem, bg, phone) in enumerate(rows):
        sel = i == selected
        mark = Text("❯", style=f"bold {ACCENT}") if sel else Text(" ")
        wstyle = f"bold {ACCENT}" if bg else "bright_black"
        t.add_row(
            mark,
            Text(name, style="bold white" if sel else "white"),
            Text(br, style="green"),
            Text(("● " if bg else "▣ ") + where, style=wstyle),
            Text(st, style="yellow" if st == "працює" else "bright_black"),
            Text(at, style="bright_black"),
            Text(mem, style="white"),
            Text("з телефона" if phone else "", style="bright_black italic"),
            style="on #2a2420" if sel else "",
        )
    return t


tabs = Text.assemble((" Проєкти ", "bright_black"), ("  "), (" Сесії ", f"bold black on {ACCENT}"), ("   4 живі · 2 у фоні · 1,8 ГБ", "bright_black"))
hint = Text("Фонову сесію можна відкрити у вкладці Warp або зупинити. Сесії у вкладках — лише перегляд.", style="bright_black italic")
save(
    "04-sessions",
    header(), "", tabs, "",
    Panel(sessions_table(0), border_style="bright_black", padding=(0, 1)), "",
    hint, "",
    footer([("↑↓", "вибір"), ("Enter", "відкрити у вкладці"), ("x", "зупинити"), ("Tab", "проєкти"), ("q", "вийти")]),
    title="cdp sessions",
)

# 5. Запуск диспетчера
lines = Group(
    Text.assemble(("~ ", "green"), ("❯ ", ACCENT), ("cdp dispatcher", "bold white")),
    "",
    Text.assemble(("✔ ", "green"), ("Тека диспетчера: ", "white"), ("~/.config/cdp/hub", "cyan")),
    Text.assemble(("✔ ", "green"), ("Remote Control: сервер ", "white"), ("«Диспетчер»", "bold white"), (" — у простої без сесії Claude", "white")),
    Text.assemble(("ℹ ", "cyan"), ("Мак не має засинати, поки тебе немає. Кришка закрита = сон.", "bright_black")),
    "",
    Text.assemble(("✔ ", "green"), ("У простої немає жодної сесії Claude — лише сервер", "white")),
    "",
    Text("──────── далі працює claude remote-control · Ctrl+C — зупинити ────────", style="bright_black"),
)
save("05-dispatcher", lines, title="Warp — Диспетчер")


# 6–7. Телефон: схематичний чат із диспетчером (не копія інтерфейсу застосунку)
def phone(name, title, messages):
    W, H = 360, 720
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        'font-family="-apple-system, Segoe UI, Roboto, sans-serif">',
        f'<rect x="4" y="4" width="{W-8}" height="{H-8}" rx="44" fill="#16181d" stroke="#3a3d45" stroke-width="3"/>',
        f'<rect x="{W/2-50}" y="18" width="100" height="24" rx="12" fill="#000"/>',
        f'<text x="{W/2}" y="78" fill="#e6e6e6" font-size="16" font-weight="600" text-anchor="middle">{title}</text>',
        f'<text x="{W/2}" y="98" fill="#8a8f98" font-size="11" text-anchor="middle">Remote Control · Мак удома</text>',
        f'<line x1="24" y1="112" x2="{W-24}" y2="112" stroke="#2a2d34"/>',
    ]
    y = 132
    for who, text in messages:
        lines_ = text.split("\n")
        h = 16 + 18 * len(lines_)
        bw = min(W - 90, max(len(l) for l in lines_) * 7.4 + 24)
        if who == "me":
            x = W - 24 - bw
            fill, color = "#d97757", "#fff"
        else:
            x = 24
            fill, color = "#262a31", "#e6e6e6"
        parts.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{h}" rx="14" fill="{fill}"/>')
        for i, l in enumerate(lines_):
            l = l.replace("&", "&amp;").replace("<", "&lt;")
            parts.append(f'<text x="{x+12}" y="{y+22+18*i}" fill="{color}" font-size="13">{l}</text>')
        y += h + 12
    parts.append(f'<rect x="20" y="{H-76}" width="{W-40}" height="44" rx="22" fill="#262a31"/>')
    parts.append(f'<text x="40" y="{H-48}" fill="#6b7079" font-size="13">Повідомлення…</text>')
    parts.append("</svg>")
    (OUT / f"{name}.svg").write_text("\n".join(parts), encoding="utf-8")
    print("✔", name)


phone("06-phone-unlocked", "Диспетчер", [
    ("me", "новий проєкт"),
    ("bot", "1 shop-api · 2 mobile-app · 3 blog\n4 notes · 5 infra · 6 landing\nабо напиши частину назви"),
    ("me", "2"),
    ("bot", "mobile-app (⎇ feature/push).\nНова сесія чи продовжити останню?"),
    ("me", "нова"),
    ("bot", "✔ Відкрив вкладку Warp.\nСесія «mobile-app» уже в списку\nсесій застосунку — переходь туди."),
])

phone("07-phone-locked", "Диспетчер", [
    ("me", "shop-api, продовж останню"),
    ("bot", "Вкладка Warp не відповіла за 15 с\n(можливо, Warp закритий)."),
    ("bot", "✔ Запустив сесію «shop-api» у фоні\nз Remote Control, вона вже в списку.\nЗа Маком відкриєш її у вкладці:\ncdp sessions → Enter."),
    ("me", "що зараз працює?"),
    ("bot", "4 сесії: shop-api і infra у фоні,\nmobile-app і blog у вкладках."),
])

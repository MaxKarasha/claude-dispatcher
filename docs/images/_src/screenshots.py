"""Справжні знімки екрана cdp на вигаданих даних (для README).

Запуск:  uv run python docs/images/_src/screenshots.py
Створює тимчасову «домашню» теку з вигаданими проєктами, історією Claude й git,
відкриває TUI у тестовому режимі Textual і зберігає SVG у docs/images/.
"""

import asyncio
import json
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
HOME = Path(tempfile.mkdtemp(prefix="cdp-demo-")) / "olena"

PROJECTS = [
    ("code/shop-api", "github.com/acme/shop-api", "main", 12 * 60, True),
    ("code/mobile-app", "gitlab.example.com/team/mobile", "feature/push", 26 * 3600, False),
    ("code/blog", "github.com/olena/blog", "main", 3 * 86400, False),
    ("Documents/Obsidian/notes", None, None, 5 * 86400, False),
    ("work/infra", "gitlab.example.com/ops/infra", "develop", 7 * 86400, False),
    ("code/landing", "github.com/acme/landing", "redesign", 14 * 86400, False),
    ("Movies/family-2026", None, None, 30 * 86400, False),
]


def setup() -> None:
    os.environ["HOME"] = str(HOME)
    os.environ["CDP_CONFIG_DIR"] = str(HOME / ".config/cdp")
    os.environ["CDP_STATE_DIR"] = str(HOME / ".local/state/cdp")
    os.environ["CDP_CLAUDE_DIR"] = str(HOME / ".claude")
    os.environ["CDP_CLAUDE_JSON"] = str(HOME / ".claude.json")
    now = time.time()
    for i, (rel, repo, branch, age, _) in enumerate(PROJECTS):
        p = HOME / rel
        p.mkdir(parents=True)
        if repo:
            (p / ".git").mkdir()
            (p / ".git/HEAD").write_text(f"ref: refs/heads/{branch}\n")
            (p / ".git/config").write_text(f'[remote "origin"]\n\turl = git@{repo.replace("/", ":", 1)}.git\n')
        d = HOME / ".claude/projects" / f"p{i}"
        d.mkdir(parents=True)
        f = d / "s.jsonl"
        f.write_text(json.dumps({"cwd": str(p)}) + "\n")
        os.utime(f, (now - age, now - age))


async def shoot() -> None:
    from claude_dispatcher import catalog, sessions
    from claude_dispatcher.sessions import LiveSession
    from claude_dispatcher.tui.app import CdpApp

    catalog.load()
    for rel, *_, pinned in PROJECTS:
        if pinned:
            catalog.update(HOME / rel, pinned=True)
    catalog.add(HOME / "code/new-idea", name="new-idea")

    def live(rel, kind, short, status, hour, mb, phone):
        name = Path(rel).name
        return LiveSession(pid=1, short_id=short, session_id=short, name=name, cwd=HOME / rel, kind=kind,
                           status=status, started_at=datetime(2026, 12, 2, *hour), rss_mb=mb, project=name,
                           from_phone=phone)

    sessions.list_live = lambda: [
        live("code/shop-api", "background", "378e5faa", "idle", (13, 47), 412, True),
        live("work/infra", "background", "9de56eac", "busy", (14, 2), 388, True),
        live("code/mobile-app", "interactive", "86dd8333", "busy", (8, 12), 456, True),
        live("code/blog", "interactive", "8e04c1ce", "idle", (9, 30), 602, False),
    ]

    sessions.dispatcher_running = lambda: True
    home = CdpApp(start_screen="home")
    async with home.run_test(size=(112, 26)) as pilot:
        await home.workers.wait_for_complete()
        await pilot.pause()
        home.save_screenshot(filename="screen-home.svg", path=str(OUT))

    app = CdpApp()
    async with app.run_test(size=(104, 30)) as pilot:
        await pilot.pause()
        await pilot.press("right")
        await pilot.pause()
        app.save_screenshot(filename="screen-projects.svg", path=str(OUT))
        await pilot.press("enter", "down", "down", "right")
        await pilot.pause()
        app.save_screenshot(filename="screen-survey.svg", path=str(OUT))
        await pilot.press("escape", "tab")
        await pilot.pause(0.3)
        app.save_screenshot(filename="screen-sessions.svg", path=str(OUT))
    print("✔ docs/images/screen-*.svg")


if __name__ == "__main__":
    setup()
    asyncio.run(shoot())

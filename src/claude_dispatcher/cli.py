"""Командний рядок cdp."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace

from . import config, registry, tickets


def _project_json(p) -> dict:
    return {"name": p.name, "path": str(p.path)}


def _emit(data: dict, as_json: bool, text: str) -> None:
    print(json.dumps(data, ensure_ascii=False) if as_json else text)


def _resolve(query: str, as_json: bool, archived: bool = False):
    """Проєкт або код виходу: 3 — кілька збігів, 4 — не знайдено."""
    try:
        return registry.resolve(query, archived=archived)
    except registry.AmbiguousProject as e:
        cands = [_project_json(p) for p in e.candidates]
        _emit({"status": "ambiguous", "candidates": cands, "error": str(e)}, as_json,
              str(e) + ":\n" + "\n".join(f"  {c['name']}  {c['path']}" for c in cands))
        return 3
    except registry.ProjectNotFound as e:
        _emit({"status": "not-found", "error": str(e)}, as_json, str(e))
        return 4


def _ago(dt) -> str:
    if dt is None:
        return "ще не запускався"
    from datetime import datetime
    sec = (datetime.now() - dt).total_seconds()
    if sec < 3600:
        return f"{max(1, int(sec // 60))} хв тому"
    if sec < 86400:
        return f"{int(sec // 3600)} год тому"
    days = int(sec // 86400)
    return "учора" if days == 1 else f"{days} дн. тому"


def cmd_list(a) -> int:
    ps = registry.load(archived=a.archived)
    names = registry.display_names(ps)
    if a.json:
        print(json.dumps([{"name": names[p.path], "path": str(p.path), "repo": p.repo, "branch": p.branch,
                           "last_used": p.last_used.isoformat(timespec="minutes") if p.last_used else None,
                           "pinned": p.pinned, "exists": p.exists} for p in ps], ensure_ascii=False))
        return 0
    if not ps:
        print("Архів порожній." if a.archived else "Проєктів немає. Запусти claude у потрібній теці або додай: cdp add <шлях>")
    for i, p in enumerate(ps, 1):
        star = "★ " if p.pinned else ""
        branch = f"  ⎇ {p.branch}" if p.branch else ""
        print(f"{i:>2}  {star}{names[p.path]}{branch}  · {_ago(p.last_used)}" + ("" if p.exists else "  (ще не створено)"))
    return 0


def cmd_add(a) -> int:
    from . import catalog

    try:
        e = catalog.add(a.path, name=a.name)
    except ValueError as err:
        print(str(err), file=sys.stderr)
        return 1
    print(f"✔ Додано: {e.name}  {e.path}")
    return 0


def _edit_entry(a, in_archive: bool, **fields) -> int:
    from . import catalog

    p = _resolve(a.project, False, archived=in_archive)
    if isinstance(p, int):
        return p
    e = catalog.update(p.path, **fields)
    print(f"✔ {e.name}")
    return 0


def cmd_rename(a) -> int:
    return _edit_entry(a, False, name=a.name)


def cmd_archive(a) -> int:
    return _edit_entry(a, False, archived=True)


def cmd_unarchive(a) -> int:
    return _edit_entry(a, True, archived=False)


def cmd_edit(a) -> int:
    import os
    import shlex
    import subprocess

    from . import catalog

    catalog.load()
    editor = os.environ.get("EDITOR")
    argv = shlex.split(editor) if editor else ["open", "-t"]
    return subprocess.call(argv + [str(catalog.catalog_path())])


def cmd_summary(a) -> int:
    from . import procs, sessions

    ps = registry.load()
    names = registry.display_names(ps)
    ss = []
    try:
        ss = sessions.list_live()
        n_s, n_bg = len(ss), sum(s.kind == "background" for s in ss)
    except sessions.SessionsUnavailable:
        n_s = n_bg = None
    try:
        orphaned = sum(g.orphaned for g in procs.scan(sessions=ss))
    except Exception:
        orphaned = None
    data = {"projects": len(ps), "sessions": n_s, "background": n_bg, "dispatcher": sessions.dispatcher_running(),
            "orphaned_procs": orphaned,
            "recent": [{"name": names[p.path], "path": str(p.path), "branch": p.branch} for p in ps[:9]]}
    if a.json:
        print(json.dumps(data, ensure_ascii=False))
        return 0
    print(f"Проєктів: {data['projects']} · сесій: {n_s if n_s is not None else '—'} (у фоні {n_bg or 0}) · "
          f"диспетчер: {'працює' if data['dispatcher'] else 'не запущено'}"
          + (f" · ⚠ процесів без сесії: {orphaned} (cdp procs)" if orphaned else ""))
    for i, r in enumerate(data["recent"], 1):
        print(f"{i}  {r['name']}" + (f"  ⎇ {r['branch']}" if r["branch"] else ""))
    return 0


def cmd_start(a) -> int:
    from . import launch

    p = _resolve(a.project, a.json)
    if isinstance(p, int):
        return p
    cfg = config.load()
    ans = config.load_answers(p.path) or cfg.defaults
    if a.where:
        ans = replace(ans, where=a.where)
    if a.rc is not None:
        ans = replace(ans, remote_control=a.rc)
    if a.cont:
        ans = replace(ans, session="continue")
    import os

    interactive = sys.stdout.isatty() and not a.json and os.environ.get("CDP_ORIGIN") != "dispatcher"
    if ans.where == "here" and not interactive:
        ans = replace(ans, where="tab")  # без термінала «тут» неможливо: запускаємо у вкладці
    if ans.where == "here":
        launch.exec_here(p, ans, permission_mode=cfg.permission_mode)
    t = launch.start(p, ans, permission_mode=cfg.permission_mode)
    data = {"status": t.status, "ticket": t.id, "project": t.name, "path": t.project,
            "bg_session_id": t.bg_session_id, "error": t.error}
    msg = {"started": f"✔ {t.name}: відкрито вкладку Warp",
           "in-background": f"◐ {t.name}: запущено у фоні ({t.bg_session_id}). Відкрити у вкладці: cdp sessions",
           }.get(t.status, f"✖ {t.name}: не вдалося — {t.error}")
    _emit(data, a.json, msg)
    return 0 if t.status in ("started", "in-background") else 1


def cmd_run(a) -> int:
    from . import launch

    launch.run_ticket(a.ticket)
    return 0


def cmd_status(a) -> int:
    ts = tickets.list_recent(days=1)
    if a.json:
        print(json.dumps([t.__dict__ for t in ts], ensure_ascii=False))
        return 0
    if not ts:
        print("Сьогодні запусків не було.")
    for t in ts:
        print(f"{t.created_at[11:16]}  {t.name:<24} {t.where:<10} {t.status}" + (f" — {t.error}" if t.error else ""))
    return 0


def cmd_sessions(a) -> int:
    from . import sessions

    try:
        ss = sessions.list_live()
    except sessions.SessionsUnavailable as e:
        _emit({"status": "unavailable", "error": str(e)}, a.json, str(e))
        return 1
    if a.json:
        print(json.dumps([sessions.to_json(s) for s in ss], ensure_ascii=False))
        return 0
    if sys.stdout.isatty() and not a.plain:
        from .tui.app import run

        return run(start_screen="sessions")
    if not ss:
        print("Живих сесій Claude немає.")
    for s in ss:
        where = "● фон" if s.kind == "background" else "▣ вкладка"
        mem = f"{s.rss_mb:.0f} МБ" if s.rss_mb else "—"
        print(f"{s.short_id}  {(s.project or s.name)[:24]:<24} {where:<10} {s.status:<7} {s.started_at:%d.%m %H:%M}  {mem:>7}"
              + ("  з телефона" if s.from_phone else ""))
    return 0


def cmd_open(a) -> int:
    from . import sessions

    import subprocess

    try:
        s = sessions.find(a.session)
        sessions.open_in_tab(s)
    except (LookupError, ValueError, OSError, subprocess.SubprocessError, sessions.SessionsUnavailable) as e:
        print(str(e), file=sys.stderr)
        return 1
    print(f"✔ {s.project or s.name}: відкрито у вкладці Warp")
    return 0


def cmd_stop(a) -> int:
    from . import sessions

    import subprocess

    try:
        s = sessions.find(a.session)
        sessions.stop(s)
    except (LookupError, ValueError, OSError, subprocess.SubprocessError, sessions.SessionsUnavailable) as e:
        if a.json:
            _emit({"status": "failed", "error": str(e)}, True, "")
        else:
            print(str(e), file=sys.stderr)
        return 1
    name = s.project or s.name
    _emit({"status": "stopped", "id": s.short_id, "name": name}, a.json,
          f"✔ {name}: сесію закрито, розмова збережена")
    return 0


def cmd_procs(a) -> int:
    from . import procs

    if a.stop:
        try:
            g = procs.find(a.stop)
            n = procs.stop(g)
        except (LookupError, ValueError, OSError) as e:
            _emit({"status": "failed", "error": str(e)}, a.json, str(e))
            return 1
        _emit({"status": "stopped", "pid": g.pid, "label": g.label, "count": n}, a.json,
              f"✔ Зупинено «{g.label[:60]}» (PID {g.pid})" + (f" і {n - 1} дочірніх" if n > 1 else ""))
        return 0
    gs = procs.scan()
    if a.json:
        print(json.dumps([procs.to_json(g) for g in gs], ensure_ascii=False))
        return 0
    if sys.stdout.isatty() and not a.plain:
        from .tui.app import run

        return run(start_screen="procs")
    if not gs:
        print("Жодна сесія Claude зараз нічого не тримає запущеним.")
    for g in gs:
        who = procs.STATE_TEXT.get(g.state, g.state) + (f" «{g.session.name}»" if g.session else "")
        ports = " ".join(f":{p}" for p in g.ports)
        print(f"{g.pid:>6}  {g.what[:30]:<30}  {g.label[:36]:<36}  {g.where[:26]:<26}  {procs.age_text(g.age_s):>11}  "
              f"{g.rss_mb:>5.0f} МБ  {ports:<12} {who}")
    return 0


def cmd_dispatcher(a) -> int:
    from . import dispatcher

    if a.reset_hub:
        dispatcher.ensure_hub(force=True)
    return dispatcher.run(light=a.light, menu=not a.no_menu) or 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cdp", description="Диспетчер сесій Claude Code для macOS і Warp.")
    sub = p.add_subparsers(dest="command", metavar="команда")

    s = sub.add_parser("list", help="список проєктів")
    s.add_argument("--json", action="store_true")
    s.add_argument("--archived", action="store_true", help="лише архівні")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("add", help="додати проєкт у каталог (зокрема «на майбутнє»)")
    s.add_argument("path")
    s.add_argument("--name")
    s.set_defaults(func=cmd_add)

    s = sub.add_parser("rename", help="перейменувати проєкт")
    s.add_argument("project")
    s.add_argument("name")
    s.set_defaults(func=cmd_rename)

    for name, help_, fn in (("archive", "сховати проєкт в архів", cmd_archive),
                            ("unarchive", "повернути проєкт з архіву", cmd_unarchive)):
        s = sub.add_parser(name, help=help_)
        s.add_argument("project")
        s.set_defaults(func=fn)

    sub.add_parser("edit", help="відкрити projects.toml у редакторі").set_defaults(func=cmd_edit)

    sub.add_parser("p", help="картки проєктів (те саме, що екран «Проєкти»)").set_defaults(func=None)
    sub.add_parser("projects", help=argparse.SUPPRESS).set_defaults(func=None)

    s = sub.add_parser("summary", help="коротко: скільки проєктів і сесій, останні проєкти")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_summary)

    s = sub.add_parser("start", help="запустити проєкт без опитувальника")
    s.add_argument("project", help="назва, частина назви або шлях")
    w = s.add_mutually_exclusive_group()
    w.add_argument("--here", dest="where", action="store_const", const="here", help="у цьому вікні")
    w.add_argument("--tab", dest="where", action="store_const", const="tab", help="у новій вкладці Warp")
    r = s.add_mutually_exclusive_group()
    r.add_argument("--rc", dest="rc", action="store_const", const=True, help="з Remote Control")
    r.add_argument("--local", dest="rc", action="store_const", const=False, help="без Remote Control")
    s.add_argument("--continue", dest="cont", action="store_true", help="продовжити останню сесію")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_start, where=None, rc=None)

    s = sub.add_parser("_menu", help=argparse.SUPPRESS)
    s.set_defaults(func=lambda a: __import__("claude_dispatcher.tui.app", fromlist=["x"]).run_dispatcher_menu())

    s = sub.add_parser("_run", help=argparse.SUPPRESS)
    s.add_argument("ticket")
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("status", help="квитки запуску за сьогодні")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("sessions", help="живі сесії Claude")
    s.add_argument("--json", action="store_true")
    s.add_argument("--plain", action="store_true", help="простий текст без TUI")
    s.set_defaults(func=cmd_sessions)

    s = sub.add_parser("open", help="відкрити фонову сесію у вкладці Warp")
    s.add_argument("session", help="id або назва сесії")
    s.set_defaults(func=cmd_open)

    s = sub.add_parser("stop", help="закрити сесію (фонову чи у вкладці); розмова зберігається")
    s.add_argument("session", help="id або назва сесії")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_stop)

    s = sub.add_parser("procs", help="процеси від сесій Claude: сервери, скрипти; зупинити забуте")
    s.add_argument("--json", action="store_true")
    s.add_argument("--plain", action="store_true", help="простий текст без TUI")
    s.add_argument("--stop", metavar="PID|порт|назва", help="зупинити процес разом із дочірніми")
    s.set_defaults(func=cmd_procs)

    s = sub.add_parser("dispatcher", help="запустити диспетчер (сервер Remote Control)")
    s.add_argument("--reset-hub", action="store_true", help="перезаписати CLAUDE.md і settings.json хабу шаблонами")
    s.add_argument("--light", action="store_true", help="без постійної сесії: ≈150 МБ, сесію відкриваєш сам")
    s.add_argument("--no-menu", action="store_true", help="без меню: вкладка повністю віддається серверу")
    s.set_defaults(func=cmd_dispatcher)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = build_parser()
    commands = set(parser._subparsers._group_actions[0].choices)  # noqa: SLF001
    if not argv or argv[0] in ("p", "projects") or (argv[0] not in commands and not argv[0].startswith("-")):
        from .tui.app import run

        if not argv:
            return run(initial_query=None, start_screen="home")
        query = None if argv[0] in ("p", "projects") else " ".join(argv)
        return run(initial_query=query, start_screen="projects")
    args = parser.parse_args(argv)
    from .catalog import CatalogError
    from .config import ConfigError

    try:
        return args.func(args)
    except (CatalogError, ConfigError) as e:
        _emit({"status": "config-error", "error": str(e)}, getattr(args, "json", False), f"cdp: {e}")
        return 2

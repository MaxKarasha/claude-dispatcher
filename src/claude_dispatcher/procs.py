"""Процеси, які запустили сесії Claude: dev-сервери, watch-скрипти, цикли очікування.

Звідки беремо:
- **сесія жива** — дерево процесів: прямі нащадки процесу `claude`, які створив інструмент Bash
  (обгортка `zsh -c source …/shell-snapshots/snapshot-… eval '<команда>'`), разом з усіма їхніми дітьми;
- **сесію закрито** — процес «осиротів» (батьком став launchd, PID 1). Такі показуємо, якщо їхня
  робоча тека лежить у теці проєкту з каталогу або це та сама обгортка Bash.

Яка сесія запустила осиротілий процес, ОС уже не скаже (оточення чужих процесів macOS не віддає).
Тому кожне сканування запамʼятовує «PID + час старту → сесія» у `procs_seen.json`: якщо `cdp` бачив
процес, поки сесія жила, то й після її закриття покаже, звідки він.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .history import norm
from .paths import state_dir

WRAPPER_MARK = "/shell-snapshots/snapshot-"
_SYSTEM_PREFIXES = ("/System/", "/usr/libexec/", "/usr/sbin/", "/sbin/", "/Library/", "/Applications/", "/opt/homebrew/Cellar/")
_PS_ENV = {**os.environ, "LC_ALL": "en_US.UTF-8", "LANG": "en_US.UTF-8"}


@dataclass
class Proc:
    pid: int
    ppid: int
    uid: int
    rss_kb: int
    cpu: float
    start: float  # epoch
    command: str


@dataclass
class SessionRef:
    short_id: str
    name: str
    project: str | None


@dataclass
class ProcGroup:
    """Один рядок списку: корінь піддерева й усі його нащадки."""

    pid: int
    start: float
    label: str
    command: str
    pids: list[int]
    cwd: Path | None
    project: str | None
    state: str  # active — сесія жива; detached — сесія жива, але процес відʼєднався; closed — сесію закрито; unknown
    session: SessionRef | None
    ports: list[int] = field(default_factory=list)
    rss_mb: float = 0.0
    cpu: float = 0.0

    @property
    def age_s(self) -> float:
        return max(0.0, time.time() - self.start)

    @property
    def orphaned(self) -> bool:
        return self.state in ("closed", "unknown")


# ---- читання системи ----

def _run(argv: list[str], timeout: float = 10) -> str:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout, env=_PS_ENV)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout or ""


def _parse_start(tokens: list[str]) -> float:
    try:
        return datetime.strptime(" ".join(tokens), "%a %b %d %H:%M:%S %Y").timestamp()
    except ValueError:
        return time.time()


def read_ps() -> dict[int, Proc]:
    out = {}
    for line in _run(["ps", "-axo", "pid=,ppid=,uid=,rss=,%cpu=,lstart=,command="]).splitlines():
        parts = line.split(None, 10)
        if len(parts) < 11 or not (parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit()):
            continue
        try:
            cpu = float(parts[4].replace(",", "."))
        except ValueError:
            cpu = 0.0
        out[int(parts[0])] = Proc(pid=int(parts[0]), ppid=int(parts[1]), uid=int(parts[2]),
                                  rss_kb=int(parts[3]) if parts[3].isdigit() else 0, cpu=cpu,
                                  start=_parse_start(parts[5:10]), command=parts[10].strip())
    return out


def _lsof_cwd(pids: list[int]) -> dict[int, Path]:
    if not pids:
        return {}
    out, pid = {}, None
    for line in _run(["lsof", "-a", "-d", "cwd", "-Fpn", "-p", ",".join(map(str, pids))]).splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            out[pid] = Path(line[1:])
    return out


def _lsof_ports() -> dict[int, list[int]]:
    out: dict[int, set[int]] = {}
    pid = None
    for line in _run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpn"]).splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            port = line.rsplit(":", 1)[-1]
            if port.isdigit():
                out.setdefault(pid, set()).add(int(port))
    return {p: sorted(v) for p, v in out.items()}


# ---- розбір ----

def is_claude(cmd: str) -> bool:
    exe = cmd.split(" ", 1)[0]
    return os.path.basename(exe) == "claude" or "/claude/versions/" in exe


def _claude_name(cmd: str) -> str | None:
    m = re.search(r"(?:^|\s)(?:-n|--name)\s+(\S+)", cmd)
    return m.group(1) if m else None


def label_of(cmd: str) -> str:
    """Людська назва: для обгортки Bash — сама команда з eval, інакше команда без шляху до бінарника."""
    if WRAPPER_MARK in cmd:
        m = re.search(r"eval '(.*?)' < /dev/null", cmd, re.S)
        if m:
            text = m.group(1).replace("'\"'\"'", "'").replace("\\012", "; ").replace("\n", "; ")
            text = re.sub(r"^cd\s+(\"[^\"]*\"|'[^']*'|\S+)\s*(&&|;)\s*", "", text.strip())
            return re.sub(r"\s+", " ", text).strip() or "bash"
        return "bash (Claude)"
    exe, _, rest = cmd.partition(" ")
    return (os.path.basename(exe) + (" " + rest if rest else "")).strip()


def _ancestors(table: dict[int, Proc], pid: int) -> set[int]:
    out = {pid}
    while pid in table and table[pid].ppid not in out and table[pid].ppid > 0:
        pid = table[pid].ppid
        out.add(pid)
    return out


def _children(table: dict[int, Proc]) -> dict[int, list[int]]:
    kids: dict[int, list[int]] = {}
    for p in table.values():
        kids.setdefault(p.ppid, []).append(p.pid)
    return kids


def subtree(kids: dict[int, list[int]], root: int) -> list[int]:
    out, stack = [], [root]
    while stack:
        pid = stack.pop()
        if pid in out:
            continue
        out.append(pid)
        stack.extend(kids.get(pid, []))
    return out


def _is_system(cmd: str) -> bool:
    exe = cmd.split(" ", 1)[0]
    return exe.startswith(_SYSTEM_PREFIXES) or ".app/Contents/" in cmd or exe.startswith(os.path.expanduser("~/Library/"))


def _projects() -> dict[Path, str]:
    try:
        from . import catalog
        home = norm("~")
        return {e.path: e.name for e in catalog.load() if e.path not in (home, Path("/"))}
    except Exception:
        return {}


def project_of(cwd: Path | None, projects: dict[Path, str]) -> tuple[Path, str] | None:
    """Найглибша тека проєкту, в якій лежить cwd."""
    if cwd is None:
        return None
    best = None
    for path, name in projects.items():
        if cwd == path or path in cwd.parents:
            if best is None or len(path.parts) > len(best[0].parts):
                best = (path, name)
    return best


# ---- памʼять «PID → сесія» ----

def _seen_file() -> Path:
    return state_dir() / "procs_seen.json"


def _key(p: Proc) -> str:
    return f"{p.pid}:{int(p.start)}"


def _load_seen() -> dict[str, dict]:
    try:
        data = json.loads(_seen_file().read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_seen(seen: dict[str, dict]) -> None:
    f = _seen_file()
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(seen, ensure_ascii=False))
        tmp.replace(f)
    except OSError:
        pass


# ---- головне ----

def scan(sessions: list | None = None) -> list[ProcGroup]:
    """Усі процеси від сесій Claude. `sessions` — готовий результат sessions.list_live(), щоб не кликати claude вдруге."""
    if sessions is None:
        from . import sessions as sess
        try:
            sessions = sess.list_live()
        except sess.SessionsUnavailable:
            sessions = []
    table = read_ps()
    if not table:
        return []
    kids = _children(table)
    mine = _ancestors(table, os.getpid())
    me_uid = os.getuid()
    projects = _projects()

    live: dict[int, SessionRef] = {s.pid: SessionRef(s.short_id, s.name, s.project) for s in sessions}
    for p in table.values():  # сесії, яких немає в `claude agents` (старі версії тощо)
        if p.uid == me_uid and is_claude(p.command) and p.pid not in live and "--chrome-native-host" not in p.command \
                and " remote-control " not in f" {p.command} ":
            live[p.pid] = SessionRef(str(p.pid), _claude_name(p.command) or "claude", None)
    live_ids = {s.short_id: s for s in live.values()}

    roots: list[tuple[int, SessionRef | None]] = []
    for spid, ref in live.items():
        for c in kids.get(spid, []):
            if c in table and WRAPPER_MARK in table[c].command and c not in mine:
                roots.append((c, ref))
    orphans = [p.pid for p in table.values()
               if p.ppid == 1 and p.uid == me_uid and p.pid not in mine
               and not is_claude(p.command) and not _is_system(p.command)]
    cwds = _lsof_cwd([r for r, _ in roots] + orphans)
    for o in orphans:
        cwd = cwds.get(o)
        if WRAPPER_MARK in table[o].command or project_of(cwd, projects):
            roots.append((o, None))

    seen = _load_seen()
    ports = _lsof_ports()
    groups = []
    for root, ref in roots:
        pids = [p for p in subtree(kids, root) if p in table and not is_claude(table[p].command)]
        if not pids or mine & set(pids):
            continue
        rp = table[root]
        if ref is not None:
            state = "active"
            for p in pids:
                seen[_key(table[p])] = {"id": ref.short_id, "name": ref.name, "project": ref.project}
        else:
            hit = next((seen[_key(table[p])] for p in pids if _key(table[p]) in seen), None)
            if hit:
                ref = live_ids.get(hit["id"]) or SessionRef(hit["id"], hit["name"], hit.get("project"))
                state = "detached" if hit["id"] in live_ids else "closed"
            else:
                state = "unknown"
        cwd = cwds.get(root)
        proj = project_of(cwd, projects)
        label = label_of(rp.command)
        groups.append(ProcGroup(
            pid=root, start=rp.start, label=label, command=rp.command, pids=pids, cwd=cwd,
            project=(ref.project if ref and ref.project else None) or (proj[1] if proj else None),
            state=state, session=ref,
            ports=sorted({port for p in pids for port in ports.get(p, [])}),
            rss_mb=round(sum(table[p].rss_kb for p in pids) / 1024, 1),
            cpu=round(sum(table[p].cpu for p in pids), 1),
        ))
    alive_keys = {_key(p) for p in table.values()}
    _save_seen({k: v for k, v in seen.items() if k in alive_keys})
    return sorted(groups, key=lambda g: (not g.orphaned, -g.age_s))


def find(query: str, groups: list[ProcGroup] | None = None) -> ProcGroup:
    gs = scan() if groups is None else groups
    q = query.strip().lower()
    if q.lstrip(":").isdigit():  # PID, а якщо такого немає — порт («5310» чи «:5310»)
        n = int(q.lstrip(":"))
        hits = [g for g in gs if n in g.pids] or [g for g in gs if n in g.ports]
    else:
        hits = [g for g in gs if q in g.label.lower() or q in (g.project or "").lower()]
    if len(hits) == 1:
        return hits[0]
    raise LookupError("Процес не знайдено" if not hits else
                      "Кілька процесів підходять: " + ", ".join(f"{g.label[:40]} (PID {g.pid})" for g in hits))


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop(g: ProcGroup, grace: float = 3.0) -> int:
    """Зупиняє корінь і всіх нащадків: SIGTERM, через `grace` с — SIGKILL. Повертає, скільки процесів зупинено."""
    table = read_ps()
    root = table.get(g.pid)
    if root is None or abs(root.start - g.start) > 2:  # PID міг дістатися іншому процесу
        raise LookupError(f"«{g.label[:40]}» уже завершився.")
    mine = _ancestors(table, os.getpid())
    pids = [p for p in subtree(_children(table), g.pid) if not is_claude(table[p].command)]
    if mine & set(pids):
        raise ValueError("це процес, з якого запущено cdp")
    for p in reversed(pids):  # спершу діти, щоб npm не встиг перезапустити node
        try:
            os.kill(p, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    end = time.time() + grace
    while time.time() < end and any(_alive(p) for p in pids):
        time.sleep(0.1)
    for p in pids:
        if _alive(p):
            try:
                os.kill(p, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    return len(pids)


def age_text(sec: float) -> str:
    if sec < 60:
        return f"{int(sec)} с"
    if sec < 3600:
        return f"{int(sec // 60)} хв"
    if sec < 86400:
        h, m = divmod(int(sec // 60), 60)
        return f"{h} год {m} хв" if m else f"{h} год"
    d, h = divmod(int(sec // 3600), 24)
    return f"{d} дн {h} год" if h else f"{d} дн"


STATE_TEXT = {"active": "сесія активна", "detached": "сесія активна, процес відʼєднався",
              "closed": "сесію закрито", "unknown": "сесія невідома"}


def to_json(g: ProcGroup) -> dict:
    return {"pid": g.pid, "label": g.label, "command": g.command, "pids": g.pids,
            "cwd": str(g.cwd) if g.cwd else None, "project": g.project, "state": g.state,
            "session": {"id": g.session.short_id, "name": g.session.name} if g.session else None,
            "state_text": STATE_TEXT.get(g.state, g.state), "orphaned": g.orphaned,
            "ports": g.ports, "rss_mb": g.rss_mb, "cpu": g.cpu, "age_s": int(g.age_s), "age": age_text(g.age_s),
            "started_at": datetime.fromtimestamp(g.start).isoformat(timespec="seconds")}

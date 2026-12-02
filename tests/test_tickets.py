import json
import re
import threading
import time
from datetime import datetime, timedelta

from claude_dispatcher import tickets
from claude_dispatcher.paths import state_dir


def _new(**kw):
    base = dict(project="/tmp/a b/проєкт", name="проєкт", session="new", remote_control=True, where="tab", permission_mode=None)
    base.update(kw)
    return tickets.create(**base)


def test_create_and_get_roundtrip(tmp_env):
    t = _new()
    assert t.status == "created"
    assert tickets.get(t.id) == t


def test_id_format(tmp_env):
    assert re.fullmatch(r"t-\d{8}-\d{4}-[0-9a-f]{4}", _new().id)


def test_update_is_atomic(tmp_env):
    t = _new()
    stop = False
    errors = []

    def reader():
        while not stop:
            try:
                json.loads((state_dir() / "tickets" / f"{t.id}.json").read_text())
            except ValueError as e:
                errors.append(e)

    th = threading.Thread(target=reader)
    th.start()
    for i in range(200):
        tickets.update(t.id, error=f"x{i}" * 50)
    stop = True
    th.join()
    assert errors == []


def test_wait_for_returns_on_status(tmp_env):
    t = _new()
    threading.Timer(0.2, lambda: tickets.update(t.id, status="started")).start()
    assert tickets.wait_for(t.id, {"started"}, timeout=3).status == "started"


def test_wait_for_times_out_marks_failed(tmp_env):
    t = _new()
    r = tickets.wait_for(t.id, {"started"}, timeout=0.3)
    assert r.status == "failed" and "0.3" in r.error


def test_cleanup_removes_old_finished_only(tmp_env):
    old_done, old_bg, fresh = _new(), _new(), _new()
    tickets.update(old_done.id, status="started")
    tickets.update(old_bg.id, status="in-background")
    past = (datetime.now() - timedelta(days=8)).isoformat(timespec="seconds")
    for t in (old_done, old_bg):
        f = state_dir() / "tickets" / f"{t.id}.json"
        d = json.loads(f.read_text())
        d["updated_at"] = past
        f.write_text(json.dumps(d))
    assert tickets.cleanup(days=7) == 1
    ids = {t.id for t in tickets.list_recent(days=30)}
    assert ids == {old_bg.id, fresh.id}

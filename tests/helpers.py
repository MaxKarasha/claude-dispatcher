import json
import os
import time
from pathlib import Path


def add_history(claude_dir: Path, cwd: Path, *, mtime: float | None = None, first_lines: int = 0, session: str = "s1") -> Path:
    """Створює фейковий jsonl історії Claude для теки cwd."""
    enc = str(cwd).replace("/", "-").replace(" ", "-").replace(".", "-")
    d = claude_dir / "projects" / enc
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{session}.jsonl"
    lines = [json.dumps({"type": "summary", "summary": "x"}) for _ in range(first_lines)]
    lines.append(json.dumps({"type": "user", "cwd": str(cwd), "sessionId": session}))
    f.write_text("\n".join(lines) + "\n")
    if mtime is not None:
        os.utime(f, (mtime, mtime))
    return f


def make_dir(root: Path, *parts: str) -> Path:
    p = root.joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


NOW = time.time()

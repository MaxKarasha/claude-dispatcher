"""Заміри памʼяті й процесора процесу (наприклад, сервера `claude remote-control`).

Запуск:  python3 bench/rc_server.py <pid> [--minutes 10] [--every 5]

Раз на N секунд читає `ps -o rss=,time=` для процесу та всіх його нащадків
і наприкінці друкує середню й максимальну памʼять (МБ) і середній % процесора.
"""

import argparse
import subprocess
import sys
import time


def tree(pid: int) -> list[int]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout
    children: dict[int, list[int]] = {}
    for line in out.splitlines():
        p, pp = (int(x) for x in line.split())
        children.setdefault(pp, []).append(p)
    result, stack = [], [pid]
    while stack:
        p = stack.pop()
        result.append(p)
        stack.extend(children.get(p, []))
    return result


def cpu_seconds(t: str) -> float:
    parts = [float(x) for x in t.replace("-", ":").split(":")]
    secs = 0.0
    for x in parts:
        secs = secs * 60 + x
    return secs


def sample(pid: int) -> tuple[float, float]:
    pids = ",".join(str(p) for p in tree(pid))
    out = subprocess.run(["ps", "-o", "rss=,time=", "-p", pids], capture_output=True, text=True).stdout
    rss = cpu = 0.0
    for line in out.splitlines():
        r, t = line.split()
        rss += int(r) / 1024
        cpu += cpu_seconds(t)
    return rss, cpu


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pid", type=int)
    ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--every", type=float, default=5)
    a = ap.parse_args()
    rss0, cpu0 = sample(a.pid)
    t0 = time.monotonic()
    samples = [rss0]
    while time.monotonic() - t0 < a.minutes * 60:
        time.sleep(a.every)
        try:
            rss, cpu = sample(a.pid)
        except ValueError:
            print("процес завершився", file=sys.stderr)
            return 1
        samples.append(rss)
    elapsed = time.monotonic() - t0
    print(f"тривалість: {elapsed / 60:.1f} хв, вимірів: {len(samples)}")
    print(f"памʼять: середня {sum(samples) / len(samples):.0f} МБ, максимум {max(samples):.0f} МБ")
    print(f"процесор: {(cpu - cpu0) / elapsed * 100:.2f}% (усього {cpu - cpu0:.1f} с)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

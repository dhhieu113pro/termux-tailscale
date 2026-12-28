#!/data/data/com.termux/files/usr/bin/python3
"""Recover a running Termux tailscaled after a missed network change."""

import json
import os
from pathlib import Path
import subprocess
import time


def status():
    service = Path(os.environ["SVDIR"]) / "tailscaled"
    if (service / "down").exists():
        return None
    pid = (service / "supervise/pid").read_text().strip()
    if not pid.isdecimal() or int(pid) == 0:
        return None
    raw = subprocess.check_output(
        ["tailscale", "status", "--json", "--peers=false"],
        env={**os.environ, "LD_PRELOAD": ""}, timeout=8,
    )
    data = json.loads(raw)
    if data["BackendState"] == "Running":
        online = data["Self"]["Online"]
        if isinstance(online, bool):
            return pid, online
    return None


def reachable():
    return subprocess.run(
        ["curl", "-q", "--noproxy", "*", "-fsI", "--max-time", "8",
         "https://controlplane.tailscale.com/"],
        stdout=subprocess.DEVNULL, timeout=10,
    ).returncode == 0


def restart():
    # runit replaces a terminated process only when the service is wanted up.
    subprocess.run(["sv", "term", "tailscaled"], check=True, timeout=10)
    print("Tailscale remained offline with HTTPS available. Sent TERM.", flush=True)


class Watchdog:
    def __init__(self):
        self.offline_pid = None
        self.attempted = False

    def check(self):
        current = status()
        if not current or current[1]:
            self.offline_pid = None
            if current:
                self.attempted = False
            return
        if self.offline_pid == current[0] and not self.attempted:
            if reachable() and status() == current:
                restart()
                self.attempted = True
        self.offline_pid = current[0]


def main():
    monitor = Watchdog()
    # Count suspend time and run on wake without taking another wake lock.
    timer = os.timerfd_create(time.CLOCK_BOOTTIME)
    while True:
        try:
            monitor.check()
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
            monitor.offline_pid = None
            print(f"Check skipped: {type(exc).__name__}", flush=True)
        os.timerfd_settime(timer, initial=60)
        os.read(timer, 8)


if __name__ == "__main__":
    main()

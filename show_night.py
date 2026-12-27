#!/usr/bin/env python3
"""Start a score update every 15 minutes until midnight Pacific. Run by show-night.yml."""
import json, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
LONGEST = timedelta(hours=5, minutes=40)  # GitHub stops a job after six hours; the next one takes over


def times(now):
    """Quarter hours from now to midnight. A start delayed past midnight gets one update at once."""
    night = (now - timedelta(hours=12)).date()
    midnight = datetime.combine(night + timedelta(days=1), datetime.min.time(), PACIFIC)
    t = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0) + timedelta(minutes=15)
    found = []
    while t <= min(midnight, now + LONGEST):
        found.append(t)
        t += timedelta(minutes=15)
    return found or [now]


if __name__ == "__main__":
    now = datetime.now(PACIFIC)
    league = json.loads((Path(__file__).parent / "data/rosters.json").read_text())["league"]
    if (now - timedelta(hours=12)).date().isoformat() > league["end"]:
        print("The season is over, so there is nothing to update")
        sys.exit()
    plan = times(now)
    print(f"{len(plan)} updates, {plan[0]:%H:%M} to {plan[-1]:%H:%M} Pacific", flush=True)
    for t in plan:
        time.sleep(max(0, t.timestamp() - time.time()))
        done = subprocess.run(["gh", "workflow", "run", "scoreboard.yml", "--ref", "main"])
        print(f"{t:%H:%M} {'started' if done.returncode == 0 else 'could not start'}", flush=True)

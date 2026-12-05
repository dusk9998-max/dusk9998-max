"""Check deployed freshness; optionally dispatch the existing refresh workflow."""

import argparse
import json
import subprocess
from datetime import datetime, timezone
from urllib.request import Request, urlopen

REPO = "dusk9998-max/dusk9998-max"
SITE = "https://dusk9998-max.github.io/dusk9998-max/stats.json"
ACTIVE = {"queued", "in_progress", "waiting", "pending", "requested"}


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True,
                          text=True, timeout=60).stdout


def read_stats(now):
    request = Request(f"{SITE}?watchdog={int(now.timestamp())}",
                      headers={"Cache-Control": "no-cache"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def check(stats, now, dispatch=False, run_gh=gh):
    """Fail closed on invalid data or API errors; never dispatch over active work."""
    if stats.get("version") not in (1, 2):
        raise ValueError("Unsupported public stats version")
    updated = datetime.fromisoformat(stats["updated_at"].replace("Z", "+00:00"))
    if updated.tzinfo is None:
        raise ValueError("Public timestamp must include a timezone")
    age = (now - updated).total_seconds()
    if age < -300:
        raise ValueError("Public timestamp is unexpectedly in the future")
    result = {"updated_at": updated.isoformat(), "age_minutes": round(age / 60, 1)}
    if age < 3600:
        return {**result, "status": "fresh"}
    # Inspect the newest 100 runs, including manual and scheduled refreshes.
    runs = json.loads(run_gh("api", f"repos/{REPO}/actions/workflows/dragon.yml/runs?per_page=100&branch=main"))
    active = [run for run in runs["workflow_runs"] if run["status"] in ACTIVE]
    if active:
        return {**result, "status": "running", "run_url": active[0]["html_url"]}
    if not dispatch:
        return {**result, "status": "stale"}
    run_gh("workflow", "run", "dragon.yml", "--repo", REPO, "--ref", "main")
    return {**result, "status": "dispatched"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dispatch", action="store_true",
                        help="Trigger a refresh if stale and no run is active")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    print(json.dumps(check(read_stats(now), now, args.dispatch)))


if __name__ == "__main__":
    main()

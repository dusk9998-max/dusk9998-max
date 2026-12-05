import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from watchdog import check


class WatchdogTests(unittest.TestCase):
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)

    def stats(self, age):
        return {"version": 2, "updated_at": (self.now - timedelta(minutes=age)).isoformat()}

    def test_fresh_does_not_access_github(self):
        gh = Mock()
        self.assertEqual(check(self.stats(59), self.now, True, gh)["status"], "fresh")
        gh.assert_not_called()

    def test_stale_dry_run_does_not_dispatch(self):
        gh = Mock(return_value=json.dumps({"workflow_runs": []}))
        self.assertEqual(check(self.stats(60), self.now, False, gh)["status"], "stale")
        self.assertEqual(gh.call_count, 1)

    def test_stale_dispatches_existing_workflow_on_main(self):
        gh = Mock(side_effect=[json.dumps({"workflow_runs": [{"status": "completed"}]}), ""])
        self.assertEqual(check(self.stats(90), self.now, True, gh)["status"], "dispatched")
        self.assertEqual(gh.call_args.args,
                         ("workflow", "run", "dragon.yml", "--repo", "dusk9998-max/dusk9998-max", "--ref", "main"))

    def test_active_run_prevents_duplicate_dispatch(self):
        for status in ("queued", "in_progress", "waiting", "pending", "requested"):
            with self.subTest(status=status):
                gh = Mock(return_value=json.dumps({"workflow_runs": [{"status": status, "html_url": "run"}]}))
                result = check(self.stats(90), self.now, True, gh)
                self.assertEqual(result["status"], "running")
                self.assertEqual(result["run_url"], "run")
                self.assertEqual(gh.call_count, 1)

    def test_invalid_data_never_dispatches(self):
        for stats in ({"version": 99}, {"version": 2, "updated_at": "bad"},
                      {"version": 2, "updated_at": "2026-12-05T00:00:00"}, self.stats(-10)):
            with self.subTest(stats=stats):
                gh = Mock()
                with self.assertRaises(ValueError):
                    check(stats, self.now, True, gh)
                gh.assert_not_called()

    def test_api_failure_never_dispatches(self):
        gh = Mock(side_effect=RuntimeError("GitHub unavailable"))
        with self.assertRaises(RuntimeError):
            check(self.stats(90), self.now, True, gh)
        self.assertEqual(gh.call_count, 1)

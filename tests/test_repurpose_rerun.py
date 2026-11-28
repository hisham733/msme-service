# =============================================================================
# FILE HEADER
# file    : tests/test_repurpose_rerun.py
# role    : Tests — the guarded per-folder repurpose re-run (HOLD only)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : prove /api/repurpose/run refuses a validated/pending folder, refuses a
#           path-like name, and only starts an engine run for HOLD/validate-failed.
# pages   : /repurpose.html
# calls   : msme.receive.dashboard, msme.repurpose.runner
# called  : developer / CI (python3 -m unittest tests.test_repurpose_rerun)
# amend   : the rule lives in runner.RERUN_STATUSES; change it there and here together.
# =============================================================================
"""Tests for the re-run guard on the repurpose queue.

Run:
    python3 -m unittest tests.test_repurpose_rerun -v
"""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msme.receive import dashboard  # noqa: E402
from msme.repurpose import runner  # noqa: E402


def _json(response):
    return json.loads(response.body.decode("utf-8"))


class RerunGuardTests(unittest.TestCase):
    def test_validated_folder_is_refused(self):
        with patch.object(runner, "folder_status", return_value="rendered"):
            resp = dashboard.api_repurpose_run("Some validated article")
        self.assertEqual(resp.status_code, 409)
        self.assertIn("stuck at validation", _json(resp)["error"])

    def test_pending_folder_is_refused(self):
        with patch.object(runner, "folder_status", return_value="pending"):
            resp = dashboard.api_repurpose_run("A new folder")
        self.assertEqual(resp.status_code, 409)

    def test_missing_folder_is_404(self):
        with patch.object(runner, "folder_status", return_value=None):
            resp = dashboard.api_repurpose_run("nope")
        self.assertEqual(resp.status_code, 404)

    def test_path_like_name_is_400(self):
        for bad in ("../etc", "a/b", "a\\b", "..", "."):
            self.assertEqual(dashboard.api_repurpose_run(bad).status_code, 400, bad)

    def test_hold_folder_starts_a_run(self):
        with patch.object(runner, "folder_status", return_value="HOLD"), \
             patch.object(runner, "trigger", return_value=True), \
             patch.object(runner, "status", return_value={"running": True, "pending": 0}):
            out = dashboard.api_repurpose_run("A stuck folder")
        self.assertTrue(out["started"])
        self.assertTrue(out["running"])

    def test_no_folder_still_runs_pending(self):
        with patch.object(runner, "trigger", return_value=True) as trig, \
             patch.object(runner, "status", return_value={"running": True, "pending": 2}):
            out = dashboard.api_repurpose_run("")
        self.assertTrue(out["started"])
        trig.assert_called_once_with(None)


if __name__ == "__main__":
    unittest.main()

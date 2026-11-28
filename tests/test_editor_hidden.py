# =============================================================================
# FILE HEADER
# file    : tests/test_editor_hidden.py
# role    : Tests — hide message ids from the editor list (no deletion)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : prove data/editor_hidden.json removes an item from editor_data.build_items()
#           while the checklist row still exists.
# pages   : /editor.html
# calls   : editor_data, db, config
# called  : developer / CI (python3 -m unittest tests.test_editor_hidden)
# amend   : the file lives beside the SQLite file; a missing file means "hide nothing".
# =============================================================================
"""Tests for the editor hide list.

Run:
    python3 -m unittest tests.test_editor_hidden -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msme import config, db  # noqa: E402
from msme.receive import editor_data as ed  # noqa: E402


class EditorHiddenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.patch = patch.object(config, "SQLITE_PATH", str(self.root / "db.sqlite3"))
        self.patch.start()
        db.init_db()
        db.save_checklist({"subject": "Hidden service notice", "threadId": "t1",
                           "messageId": "m1", "date": "2026-11-26"})
        db.save_checklist({"subject": "Real press release", "threadId": "t2",
                           "messageId": "m2", "date": "2026-11-26"})

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _write(self, ids):
        (self.root / "editor_hidden.json").write_text(
            json.dumps({"message_ids": ids}), encoding="utf-8")

    def test_hidden_message_is_not_listed_but_the_row_stays(self):
        self._write(["m1"])
        subjects = [i.get("subject") for i in ed.build_items()]
        self.assertNotIn("Hidden service notice", subjects)
        self.assertIn("Real press release", subjects)
        # The data is still there — only the editor list hides it.
        rows = [r for r in db.list_checklist() if r.get("messageId") == "m1"]
        self.assertEqual(len(rows), 1)

    def test_missing_file_hides_nothing(self):
        self.assertEqual(ed._hidden_message_ids(), set())
        subjects = [i.get("subject") for i in ed.build_items()]
        self.assertIn("Hidden service notice", subjects)

    def test_blank_and_unknown_ids_are_ignored(self):
        self._write(["", "  ", "not-a-message"])
        subjects = [i.get("subject") for i in ed.build_items()]
        self.assertIn("Hidden service notice", subjects)
        self.assertIn("Real press release", subjects)


if __name__ == "__main__":
    unittest.main()

# =============================================================================
# FILE HEADER
# file    : tests/test_database_diagram.py
# role    : Tests — the generated database column map (D50)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : prove the diagram generator reads every table and column, and that the
#           id links it draws are real columns. No graphviz call, no live DB.
# pages   : n/a
# calls   : build_database_diagram, msme.db, config
# called  : developer / CI (python3 -m unittest tests.test_database_diagram)
# amend   : a new table or edge is a change HERE first, then in the generator.
# =============================================================================
"""Tests for the database diagram generator.

Run:
    python3 -m unittest tests.test_database_diagram -v
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import build_database_diagram as diagram  # noqa: E402

from msme import config, db  # noqa: E402


class DiagramTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.sqlite3"
        self.patch = patch.object(config, "SQLITE_PATH", str(self.db_path))
        self.patch.start()
        db.init_db()
        self.schema = diagram.read_schema(self.db_path)
        self.dot = diagram.build_dot(self.schema)

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_every_table_and_column_is_in_the_dot(self):
        self.assertEqual(len(self.schema), 23)
        for table, columns in self.schema.items():
            self.assertIn(f"  {table} [shape=plaintext", self.dot)
            for col in columns:
                self.assertIn(f'PORT="{col["name"]}"', self.dot,
                              f"{table}.{col['name']} missing")

    def test_primary_keys_are_marked(self):
        self.assertIn('PORT="id"', self.dot)
        self.assertIn("INTEGER PK", self.dot)

    def test_edges_point_at_real_columns(self):
        self.assertIn("checklist:id -> filter_results:checklist_id", self.dot)
        self.assertIn("emails:message_id -> checklist:messageId", self.dot)
        for src, scol, dst, dcol, _ in diagram.EDGES:
            self.assertIn(scol, [c["name"] for c in self.schema[src]],
                          f"{src}.{scol} is not a column")
            self.assertIn(dcol, [c["name"] for c in self.schema[dst]],
                          f"{dst}.{dcol} is not a column")

    def test_dot_writes_without_rendering(self):
        out = Path(self.tmp.name) / "out"
        rc = diagram.main(["--db", str(self.db_path), "--out-dir", str(out), "--no-render"])
        self.assertEqual(rc, 0)
        text = (out / "database-schema.dot").read_text()
        self.assertTrue(text.startswith("digraph database"))

    def test_missing_database_fails_cleanly(self):
        rc = diagram.main(["--db", str(Path(self.tmp.name) / "nope.sqlite3"),
                           "--out-dir", str(Path(self.tmp.name) / "x"), "--no-render"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()

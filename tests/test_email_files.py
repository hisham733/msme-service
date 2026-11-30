"""D60: archived originals -> email_file (one row per non-image file).

Run: python3 -m unittest tests.test_email_files -v
"""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from msme import config, db
from msme.receive import archive

MODEL = {"subject": "Files test", "date": "2026-11-28"}


class ArchiveOriginalsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(config, "LOCAL_ARCHIVE_DIR",
                                  str(Path(self.tmp.name) / "emails"))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_originals_list_keeps_same_name_twice(self):
        folder, up = archive.archive_email(
            MODEL, "", "",
            email_images={"note.txt": b"attachment"},
            email_originals={"note.txt": b"linked"},
            origin_sources={"note.txt": "box"})
        saved = up["originals_saved"]
        self.assertEqual(len(saved), 2)
        self.assertEqual({s["source"] for s in saved}, {"attachment", "box"})
        self.assertEqual(len({s["path"] for s in saved}), 2)
        self.assertTrue(all(Path(s["path"]).is_file() for s in saved))
        self.assertTrue(all(s["kind"] == "txt" for s in saved))
        self.assertTrue(all(s["sha1"] for s in saved))
        self.assertTrue(all(s["mime"] for s in saved))

    def test_article_md_is_not_in_originals(self):
        folder, up = archive.archive_email(
            MODEL, "the article", "Article", {})
        self.assertEqual(up["originals_saved"], [])
        self.assertTrue((Path(folder) / "Article.md").is_file())


class FileStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(config, "SQLITE_PATH",
                                  str(Path(self.tmp.name) / "files.sqlite3"))
        self.patch.start()
        db.init_db()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_save_list_replace_and_attach(self):
        db.save_checklist({"subject": "S", "messageId": "m-file"})
        row = {"name": "release.pdf", "mime": "application/pdf", "size": 123,
               "sha1": "abc", "path": "/tmp/release.pdf", "kind": "pdf",
               "source": "attachment"}
        db.save_email_file_index("m-file", None, [row])
        got = db.list_email_files("m-file")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["size"], 123)
        self.assertEqual(got[0]["source"], "attachment")
        db.attach_assets_to_checklist("m-file", 1)
        self.assertEqual(db.list_email_files("m-file")[0]["checklist_id"], 1)

        db.save_email_file_index("m-file", 1, [])
        self.assertEqual(db.list_email_files("m-file"), [])

    def test_table_exists(self):
        con = sqlite3.connect(config.SQLITE_PATH)
        cols = [r[1] for r in con.execute("PRAGMA table_info(email_file)")]
        self.assertEqual(cols, ["id", "message_id", "checklist_id", "name", "mime",
                                "size", "sha1", "path", "kind", "source", "created_at"])
        con.close()


if __name__ == "__main__":
    unittest.main()

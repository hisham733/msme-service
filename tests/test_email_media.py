"""Tests for the N-3/N-4 media index + email_image / email_links storage.

Run: python3 -m unittest tests.test_email_media -v
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from msme import config, db
from msme.receive import media_index
from msme.receive.workflow_lab import _png


class MediaIndexTests(unittest.TestCase):
    def setUp(self):
        self.patch = patch.object(config, "BODY_LOGO_MIN_DIM", 200)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_rows_kind_source_usable_chosen(self):
        rows = media_index.build_rows([
            ({"photo.png": _png(800, 600)}, "email_attachment", None),
            ({"logo.png": _png(250, 87)}, "gallery", "logo"),
            ({"icon.png": _png(40, 20)}, "body", "logo"),
        ])
        self.assertEqual(len(rows), 3)
        photo = rows[0]
        self.assertEqual(photo["kind"], "photo")
        self.assertTrue(photo["usable"])
        self.assertFalse(photo["chosen"])
        gallery = rows[1]
        self.assertEqual(gallery["source"], "gallery")
        self.assertTrue(gallery["chosen"])
        self.assertTrue(gallery["usable"])
        icon = rows[2]
        self.assertFalse(icon["usable"])          # 40x20 is below the floor
        self.assertEqual(icon["kind"], "logo")

    def test_non_image_attachment_skipped(self):
        rows = media_index.build_rows([
            ({"release.docx": b"PK\x03\x04not-an-image"}, "email_attachment", None),
        ])
        self.assertEqual(rows, [])

    def test_archive_path_resolved(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as d:
            images = Path(d) / "images"
            images.mkdir()
            (images / "logo.png").write_bytes(_png(250, 87))
            rows = media_index.build_rows(
                [({"logo.png": _png(250, 87)}, "gallery", "logo")], archive_dir=d)
            self.assertTrue(Path(rows[0]["path"]).is_file())
            self.assertTrue(rows[0]["path"].endswith("logo.png"))

    def test_row_key_is_size_not_bytes(self):
        rows = media_index.build_rows([
            ({"photo.png": _png(800, 600)}, "email_attachment", None),
        ])
        self.assertEqual(rows[0]["size"], len(_png(800, 600)))
        self.assertNotIn("bytes", rows[0])


class DbStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "test.sqlite3")
        self.patches = [
            patch.object(config, "SQLITE_PATH", self.db_path),
            patch.object(config, "BODY_LOGO_MIN_DIM", 200),
        ]
        for p in self.patches:
            p.start()
        db.init_db()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_save_and_list_link(self):
        db.save_email_link(1, "msg-1", "Subject", {
            "linkType": "report", "url": "https://wearesocial.com/digital-2027",
            "source": "docx_rels", "confidence": 0.9,
            "candidates": ["https://wearesocial.com/digital-2027"]})
        db.save_email_link(1, "msg-1", "Subject", {
            "linkType": "speech", "url": "https://kabinet.gov.my/ucapan/2027",
            "source": "email_body"})
        links = db.primary_links("msg-1")
        self.assertEqual(links["report"], "https://wearesocial.com/digital-2027")
        self.assertEqual(links["speech"], "https://kabinet.gov.my/ucapan/2027")
        self.assertEqual(len(db.list_email_links("msg-1")), 2)

    def test_link_upsert_same_type(self):
        db.save_email_link(1, "msg-2", "S", {"linkType": "report", "url": "https://a.com/r"})
        db.save_email_link(2, "msg-2", "S", {"linkType": "report", "url": "https://b.com/r"})
        rows = [r for r in db.list_email_links("msg-2") if r["link_type"] == "report"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["final_url"], "https://b.com/r")

    def test_save_and_list_media(self):
        rows = media_index.build_rows([
            ({"photo.png": _png(800, 600)}, "email_attachment", None),
            ({"logo.png": _png(250, 87)}, "gallery", "logo"),
        ])
        db.save_email_media(5, "msg-3", rows)
        got = db.list_email_media("msg-3", scope="picked")
        self.assertEqual(len(got), 2)
        sources = {r["source"] for r in got}
        self.assertEqual(sources, {"email_attachment", "gallery"})
        gallery = [r for r in got if r["source"] == "gallery"][0]
        self.assertEqual(gallery["chosen"], 1)

    def test_media_replace_clears_stale(self):
        db.save_email_media(5, "msg-4", [{"name": "a.png", "source": "email_attachment"}])
        self.assertEqual(len(db.list_email_media("msg-4", scope="picked")), 1)
        db.save_email_media(6, "msg-4", [])       # a re-run with no media clears the rows
        self.assertEqual(db.list_email_media("msg-4", scope="picked"), [])

    def test_save_media_writes_size_not_bytes(self):
        db.save_email_media(1, "msg-size", [{
            "name": "a.png", "source": "email_attachment", "size": 999}])
        row = db.list_email_media("msg-size", scope="picked")[0]
        self.assertEqual(row["size"], 999)
        self.assertNotIn("bytes", row)

    def test_bytes_column_migrates_to_size(self):
        import sqlite3
        legacy = str(Path(self.tmp.name) / "legacy.sqlite3")
        con = sqlite3.connect(legacy)
        con.execute("CREATE TABLE email_media (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " message_id TEXT, name TEXT, bytes INTEGER)")
        con.execute("INSERT INTO email_media (message_id, name, bytes) VALUES ('m','a.png',1234)")
        con.commit()
        con.close()
        with patch.object(config, "SQLITE_PATH", legacy):
            db.init_db()
            con = sqlite3.connect(legacy)
            cols = [r[1] for r in con.execute("PRAGMA table_info(email_image)")]
            self.assertIn("size", cols)
            self.assertNotIn("bytes", cols)
            got = con.execute("select size from email_image where message_id='m'").fetchone()[0]
            self.assertEqual(got, 1234)
            con.close()

    def test_role_rename_and_redundant_columns_are_dropped(self):
        import sqlite3
        legacy = str(Path(self.tmp.name) / "legacy2.sqlite3")
        con = sqlite3.connect(legacy)
        con.execute("CREATE TABLE email_media (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " message_id TEXT, role TEXT, location TEXT, is_tracking INTEGER,"
                    " is_signature INTEGER, is_inline INTEGER, dims_source TEXT)")
        con.execute("INSERT INTO email_media (message_id, role, location, is_tracking,"
                    " is_signature, is_inline, dims_source) VALUES ('m','logo','body',0,0,0,'bytes')")
        con.commit()
        con.close()
        with patch.object(config, "SQLITE_PATH", legacy):
            db.init_db()
            con = sqlite3.connect(legacy)
            cols = [r[1] for r in con.execute("PRAGMA table_info(email_image)")]
            self.assertIn("selection_role", cols)
            self.assertNotIn("role", cols)
            for gone in ("location", "is_tracking", "is_signature", "is_inline", "dims_source"):
                self.assertNotIn(gone, cols)
            self.assertEqual(con.execute("select selection_role from email_image").fetchone()[0], "logo")
            con.close()

    def test_link_role_path_rename_and_redundant_columns_dropped(self):
        import sqlite3
        legacy = str(Path(self.tmp.name) / "legacy-links.sqlite3")
        con = sqlite3.connect(legacy)
        con.execute("CREATE TABLE email_links (id INTEGER PRIMARY KEY AUTOINCREMENT,"
                    " message_id TEXT, link_type TEXT, url TEXT, anchor TEXT,"
                    " is_primary INTEGER, role TEXT, path TEXT)")
        con.execute("INSERT INTO email_links (message_id, link_type, url, anchor,"
                    " is_primary, role, path) VALUES ('m','http','https://x/r','Read',1,'article','/r')")
        con.commit()
        con.close()
        with patch.object(config, "SQLITE_PATH", legacy):
            db.init_db()
            con = sqlite3.connect(legacy)
            cols = [r[1] for r in con.execute("PRAGMA table_info(email_links)")]
            self.assertIn("link_role", cols)
            self.assertIn("url_path", cols)
            for gone in ("role", "path", "url", "anchor", "is_primary"):
                self.assertNotIn(gone, cols)
            row = con.execute("select link_role, url_path, raw_url, final_url from email_links").fetchone()
            self.assertEqual(row[0], "article")
            self.assertEqual(row[1], "/r")
            self.assertEqual(row[2], "https://x/r")
            self.assertEqual(row[3], "https://x/r")
            con.close()


if __name__ == "__main__":
    unittest.main()

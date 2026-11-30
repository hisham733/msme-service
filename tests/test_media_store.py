"""D56: archive manifest, sha1 dedupe, doc-image extraction and saved-row indexing.

Run: python3 -m unittest tests.test_media_store -v
"""
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from msme import config
from msme.receive import archive, asset_collect
from msme.receive.workflow_lab import _png

MODEL = {"subject": "Manifest test", "date": "2026-11-27"}


class ArchiveManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.patch = patch.object(config, "LOCAL_ARCHIVE_DIR", str(self.root / "emails"))
        self.patch.start()
        self.png = _png(800, 600)

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_same_bytes_saved_once_and_manifest_points_to_it(self):
        folder, up = archive.archive_email(
            MODEL, "", "", {"a.png": self.png, "b.png": self.png})
        files = [p.name for p in (Path(folder) / "images").iterdir() if p.is_file()]
        self.assertEqual(len(files), 1)
        self.assertEqual(up["saved"]["a.png"]["path"], up["saved"]["b.png"]["path"])
        self.assertEqual(up["saved"]["a.png"]["size"], len(self.png))
        self.assertTrue(Path(up["saved"]["a.png"]["path"]).is_file())

    def test_doc_images_are_extracted_and_saved(self):
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w") as z:
            z.writestr("word/media/image1.png", self.png)
        folder, up = archive.archive_email(
            MODEL, "", "", {"release.docx": bio.getvalue()})
        self.assertTrue(up["doc_images"])
        img = up["doc_images"][0]
        self.assertTrue(Path(img["path"]).is_file())
        self.assertGreater(img["size"], 0)
        self.assertTrue(img["path"].endswith(".png"))
        self.assertEqual(img["doc"], "release.docx")


class SavedRowTests(unittest.TestCase):
    def test_rows_without_a_saved_file_are_dropped(self):
        png = _png(800, 600)
        saved = {"a.png": {"path": "/tmp/a.png", "size": 10, "sha1": "abc"}}
        rows = asset_collect.build_all(
            None, body_pics={"a.png": png, "b.png": png}, saved=saved)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["path"], "/tmp/a.png")
        self.assertEqual(rows[0]["size"], 10)
        self.assertEqual(rows[0]["sha1"], "abc")

    def test_doc_and_drive_saved_rows(self):
        rows = asset_collect.build_all(
            None, saved={},
            doc_images=[{"name": "doc-x.png", "path": "/tmp/doc-x.png",
                         "size": 5, "sha1": "h", "width": 10, "height": 10,
                         "kind": "photo", "doc": "release.docx"}],
            drive_saved=[{"name": "Photo 1.jpg", "path": "/tmp/Photo 1.jpg",
                          "size": 7, "sha1": "d", "width": 20, "height": 20}])
        by_name = {r["name"]: r for r in rows}
        self.assertEqual(by_name["doc-x.png"]["source"], "doc_embed")
        self.assertEqual(by_name["doc-x.png"]["place_zone"], "document")
        self.assertEqual(by_name["Photo 1.jpg"]["source"], "drive")
        self.assertEqual(by_name["Photo 1.jpg"]["place_zone"], "linked")


if __name__ == "__main__":
    unittest.main()

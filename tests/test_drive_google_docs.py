# =============================================================================
# FILE HEADER
# file    : tests/test_drive_google_docs.py
# role    : Tests — Google-native files inside a Drive media-kit folder
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : a folder that keeps its release as a Google Doc must yield a text
#           candidate (100 MIYE, 2026-11-26) and archive an exported original.
# pages   : n/a
# calls   : msme.receive.drive_fetch, msme.receive.archive, config
# called  : developer / CI (python3 -m unittest tests.test_drive_google_docs)
# amend   : no network. The fake Drive mirrors the real files.list shape.
# =============================================================================
"""Tests for Google-native documents inside a Drive folder.

Run:
    python3 -m unittest tests.test_drive_google_docs -v
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msme import config  # noqa: E402
from msme.receive import archive, drive_fetch  # noqa: E402

DOC = {
    "ok": True,
    "name": "100 MIYE PRESS RELEASE_ENGLISH.txt",
    "mimeType": "application/vnd.google-apps.document",
    "bytes": b"For immediate release: the gala will be held on 20 December.",
    "text": "For immediate release: the gala will be held on 20 December.",
    "imageInfo": None,
}


class GoogleDocKitTests(unittest.TestCase):
    def test_google_doc_becomes_text_and_original(self):
        children = [
            {"id": "doc1", "name": "100 MIYE PRESS RELEASE_ENGLISH",
             "mimeType": "application/vnd.google-apps.document"},
            {"id": "img1", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "1000"},
        ]

        def fake_list(drive, folder_id):
            return children if folder_id == "folder" else []

        with patch.object(drive_fetch.creds, "drive", return_value=object()), \
             patch.object(drive_fetch, "_list_children", side_effect=fake_list), \
             patch.object(drive_fetch, "fetch_file", return_value=dict(DOC)):
            kit = drive_fetch.fetch_media_kit("folder")

        self.assertEqual(len(kit["mediaKit"]), 1)
        self.assertIn("For immediate release", kit["mediaKit"][0]["text"])
        self.assertEqual([i["name"] for i in kit["images"]], ["photo.jpg"])
        self.assertTrue(any(o.get("googleNative") for o in kit["originals"]))

    def test_unsupported_google_file_is_skipped(self):
        children = [{"id": "keep1", "name": "Untitled form",
                     "mimeType": "application/vnd.google-apps.form"}]
        bad = {"ok": False, "reason": "unsupported_google_file", "name": "Untitled form"}

        with patch.object(drive_fetch.creds, "drive", return_value=object()), \
             patch.object(drive_fetch, "_list_children", return_value=children), \
             patch.object(drive_fetch, "fetch_file", return_value=bad):
            kit = drive_fetch.fetch_media_kit("folder")

        self.assertEqual(kit["mediaKit"], [])
        self.assertEqual(kit["originals"], [])


class GoogleDocArchiveTests(unittest.TestCase):
    def test_google_doc_original_is_exported_not_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(config, "LOCAL_ARCHIVE_DIR", tmp), \
             patch("msme.receive.drive_fetch.fetch_file", return_value=dict(DOC)), \
             patch("msme.receive.drive_fetch._download") as raw_download:
            folder, uploaded = archive.archive_email(
                {"subject": "100 MIYE Gala Dinner", "date": "2026-11-26"},
                "article body",
                "100-MIYE-Gala",
                {},
                drive_originals=[{"name": "100 MIYE PRESS RELEASE_ENGLISH",
                                  "id": "doc1",
                                  "mimeType": "application/vnd.google-apps.document",
                                  "googleNative": True}],
                drive=object(),
            )
            saved = list(Path(folder, "originals").glob("*"))

        raw_download.assert_not_called()
        self.assertEqual(uploaded["originals"], 1)
        self.assertEqual([p.name for p in saved], ["100 MIYE PRESS RELEASE_ENGLISH.txt"])


if __name__ == "__main__":
    unittest.main()

"""D53/D54 end-to-end: pipeline -> email_image / email_links placement columns.

Run: python3 -m unittest tests.test_placement_pipeline -v

No Gmail, Drive or AI provider is called; only the external boundaries are patched.
The SQLite file and archive folder are temporary, so live data is untouched.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from msme import config, db, llm, settings_store
from msme.receive.workflow_lab import _png
from msme.receive import (
    checklist,
    collect,
    decide,
    drive_fetch,
    extract,
    gmail,
    library_update,
    pipeline,
    verify,
)

ARTICLE = "For immediate release\n\n" + ("Kuala Lumpur — the company announced a new export programme. " * 12)
VERDICT = {
    "hasArticle": True, "headline": "Test Export Programme", "subjectMatch": True,
    "subjectScore": 90, "hasPic": True, "hasLogo": True, "hasLogoInArticle": False,
    "hasImageInArticle": True, "readyToFilter": True, "reason": "test",
}
HTML = (
    '<header><img src="https://x.com/logo.png" alt="Logo"></header>'
    '<p>Intro text for the release.</p>'
    '<table><tr>'
    '<td><img src="https://x.com/a.png"><br>Alpha</td>'
    '<td><img src="https://x.com/b.png"><br>Beta</td>'
    '</tr></table>'
    '<p><a href="https://ex.com/report">Read the report</a></p>'
    '<p><img src="cid:logo1" alt="Inline logo"></p>'
)


def _model():
    return {
        "subject": "Press Release: Test Export Programme",
        "from": "Sender <sender@example.com>", "fromName": "Sender",
        "fromEmail": "sender@example.com", "threadId": "thread-1",
        "messageId": "msg-place", "rfc822MessageId": "<msg-place@example.com>",
        "date": "Tue, 18 Nov 2026 10:00:00 +0800",
        "bodyText": "Please find the press release attached. Read the report: https://ex.com/report",
        "bodyHtml": HTML, "cleanBody": "Please find the press release attached.",
        "attachments": [], "linksFound": [], "linkTexts": {},
        "bodyImageUrls": ["https://x.com/logo.png", "https://x.com/a.png", "https://x.com/b.png"],
        "cidMap": {"logo1": "logo1.png"},
        "inlineImages": {"logo1": _png(300, 300)},
    }


class _FakeResponse:
    def __init__(self, data):
        self._data = data
        self.headers = {"Content-Type": "image/png"}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return self._data if n is None or n < 0 else self._data[:n]


class PipelinePlacementTests(unittest.TestCase):
    def setUp(self):
        from msme.receive.workflow_lab import _png
        self.png = _png(800, 600)
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [
            patch.object(config, "SQLITE_PATH", str(root / "t.sqlite3")),
            patch.object(config, "LOCAL_ARCHIVE_DIR", str(root / "emails")),
            patch.object(config, "GALLERY_ENABLED", False),
            patch.object(settings_store, "get", return_value=None),
            patch.object(decide, "decide", side_effect=lambda *a, **k: {
                "chosenFileName": "", "chosenAttachmentKey": "", "chosenDocType": "press_release",
                "isEnglish": True, "imagesAvailable": False, "linkToFetch": "",
                "confidence": "high", "reason": "test"}),
            patch.object(extract, "extract", side_effect=lambda *a, **k: {
                "bodyText": ARTICLE, "chosenCandidate": "", "articleSource": "test",
                "hasLogoInArticle": False, "hasImageInArticle": True,
                "needsHumanFetch": False, "confidence": "high", "evidence": "test"}),
            patch.object(verify, "verify", side_effect=lambda *a, **k: dict(VERDICT)),
            patch.object(library_update, "classify", return_value=None),
            patch.object(gmail, "download_attachment", return_value=b""),
            patch.object(extract, "extract_text_from_bytes", return_value=ARTICLE),
            patch.object(extract, "extract_doc_images", return_value={}),
            patch.object(extract, "classify_doc_images",
                         return_value={"has_image": False, "has_logo": False,
                                       "has_photo": False, "images": [], "truncated": False}),
            patch.object(collect.urllib.request, "urlopen",
                         return_value=_FakeResponse(self.png)),
            patch.object(llm, "get_token_tally",
                         return_value={"prompt": 100, "completion": 100, "total": 200}),
            patch.object(llm, "reset_token_tally"),
            patch.object(llm, "LLMClient", side_effect=RuntimeError("no client in test")),
        ]
        for p in self.patches:
            p.start()
        db.init_db()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_pipeline_writes_placement_for_images_and_links(self):
        row = pipeline.process_model(_model(), dry_run=False)
        checklist.save_checklist(row)

        rows = db.list_email_media("msg-place", scope="all")
        by_name = {r["name"]: r for r in rows}
        self.assertEqual(by_name["bodyphoto-1.png"]["place_zone"], "header")
        self.assertEqual(by_name["bodyphoto-1.png"]["place_container"], "header")
        self.assertEqual(by_name["bodyphoto-2.png"]["place_container"], "table r1c1")
        self.assertEqual(by_name["bodyphoto-2.png"]["place_align"], "left")
        self.assertEqual(by_name["bodyphoto-3.png"]["place_container"], "table r1c2")
        self.assertEqual(by_name["bodyphoto-3.png"]["place_align"], "right")
        inline = [r for r in rows if r["name"].startswith("inline-")]
        self.assertEqual(len(inline), 1)
        self.assertEqual(inline[0]["place_near_text"], "Inline logo")

        # D56 invariant: every row points to a real file, every file has a row.
        archive_root = Path(self.tmp.name) / "emails"
        files = set()
        for d in archive_root.glob("*/images"):
            files |= {p.name for p in d.iterdir() if p.is_file()}
        paths = {Path(r["path"]).name for r in rows}
        self.assertEqual(files, paths)
        self.assertTrue(all(r["size"] > 0 for r in rows))
        self.assertTrue(all(Path(r["path"]).is_file() for r in rows))

        links = db.list_email_links("msg-place", scope="all")
        report = next(r for r in links if r["raw_url"] == "https://ex.com/report")
        self.assertEqual(report["place_near_text"], "Read the report")
        self.assertTrue(report["place_zone"])


if __name__ == "__main__":
    unittest.main()

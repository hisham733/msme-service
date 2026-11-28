# =============================================================================
# FILE HEADER
# file    : tests/test_pipeline_order.py
# role    : Tests — characterization of the receive stage order (T-059)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : freeze the receive pipeline's observable behaviour — the stage
#           sequence, the checklist row keys and the dry-run write count — so a
#           refactor of `_run_pipeline` can move code without changing results.
# pages   : n/a
# calls   : pipeline, decide, extract, verify, drive_fetch, library_update, config
# called  : developer / CI (python3 -m unittest tests.test_pipeline_order)
# amend   : these are characterization tests. If a stage is genuinely added or
#           removed, update the expected list HERE first, with the decision id.
# =============================================================================
"""Seatbelt tests for the receive pipeline (T-059).

Run:
    python3 -m unittest tests.test_pipeline_order -v

No Gmail, Drive or AI provider is called: every boundary is patched at the
module function, so the test survives the collection code moving to another file.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msme import config, db, llm, settings_store
from msme.receive import (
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
    "hasArticle": True,
    "headline": "Test Export Programme",
    "subjectMatch": True,
    "subjectScore": 90,
    "hasPic": True,
    "hasLogo": True,
    "hasLogoInArticle": False,
    "hasImageInArticle": True,
    "readyToFilter": True,
    "reason": "test",
}


def _model(**over):
    model = {
        "subject": "Press Release: Test Export Programme",
        "from": "Sender <sender@example.com>",
        "fromName": "Sender",
        "fromEmail": "sender@example.com",
        "threadId": "thread-1",
        "messageId": "msg-1",
        "rfc822MessageId": "<msg-1@example.com>",
        "date": "Tue, 18 Nov 2026 10:00:00 +0800",
        "bodyText": "Please find the press release attached.",
        "bodyHtml": "",
        "cleanBody": "Please find the press release attached.",
        "attachments": [],
        "linksFound": [],
        "linkTexts": {},
        "bodyImageUrls": [],
        "cidMap": {},
        "inlineImages": {},
    }
    model.update(over)
    return model


class _Base(unittest.TestCase):
    """Patch every outside boundary so one dry run is fully deterministic."""

    def setUp(self):
        self.trace = []
        self.decision = {
            "chosenFileName": "",
            "chosenAttachmentKey": "",
            "chosenDocType": "press_release",
            "isEnglish": True,
            "imagesAvailable": False,
            "linkToFetch": "",
            "confidence": "high",
            "reason": "test",
        }
        self.extraction = {
            "bodyText": ARTICLE,
            "chosenCandidate": "",
            "articleSource": "test",
            "hasLogoInArticle": False,
            "hasImageInArticle": True,
            "needsHumanFetch": False,
            "confidence": "high",
            "evidence": "test",
        }
        self.patches = [
            patch.object(settings_store, "get", return_value=None),
            patch.object(config, "GALLERY_ENABLED", False),
            patch.object(decide, "decide", side_effect=lambda *a, **k: self.decision),
            patch.object(extract, "extract", side_effect=lambda *a, **k: dict(self.extraction)),
            patch.object(verify, "verify", side_effect=lambda *a, **k: dict(VERDICT)),
            patch.object(library_update, "classify", return_value=None),
            patch.object(gmail, "download_attachment", side_effect=lambda *a, **k: b""),
            patch.object(extract, "extract_text_from_bytes",
                         side_effect=lambda data, name: ARTICLE if name.lower().endswith((".pdf", ".docx")) else ""),
            patch.object(extract, "extract_doc_images", return_value={}),
            patch.object(extract, "classify_doc_images",
                         return_value={"has_image": False, "has_logo": False,
                                       "has_photo": False, "images": [], "truncated": False}),
            patch.object(db, "save_email"),
            patch.object(db, "save_email_link_index"),
            patch.object(db, "save_email_image_index"),
            patch.object(db, "save_pipeline_result"),
            patch.object(db, "log_run_start"),
            patch.object(db, "log_run_end"),
            patch.object(llm, "get_token_tally",
                         return_value={"prompt": 100, "completion": 100, "total": 200}),
            patch.object(llm, "reset_token_tally"),
            patch.object(llm, "LLMClient", side_effect=RuntimeError("no client in test")),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def _run(self, model):
        row = pipeline.process_model(
            model, dry_run=True,
            trace=lambda stage, status, detail: self.trace.append((stage, status)))
        return row, [s for s, _ in self.trace]

    def _assert_no_writes(self):
        db.save_email.assert_not_called()
        db.save_email_link_index.assert_not_called()
        db.save_email_image_index.assert_not_called()
        db.save_pipeline_result.assert_not_called()
        db.log_run_start.assert_not_called()
        db.log_run_end.assert_not_called()


class AttachmentFlowTests(_Base):
    def test_attachment_article_stage_order(self):
        model = _model(attachments=[{
            "filename": "Press Release.docx", "mimeType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "size": 1234, "attachmentId": "att-1",
        }])
        row, stages = self._run(model)
        self.assertEqual(stages, [
            "decide", "load_attachments", "collect", "extract",
            "logo_scan", "gallery", "verify", "tokens", "archive", "assets",
            "report", "filter",
        ])
        self.assertEqual({k for k in row if not k.startswith("_")}, {
            "subject", "threadId", "messageId", "rfc822MessageId", "date",
            "folderId", "folderUrl", "articleFile", "hasArticle", "hasPic",
            "hasLogo", "hasUsableLogo", "hasLogoInArticle", "hasImageInArticle",
            "subjectMatch", "subjectScore", "readyToFilter", "emailType",
        })
        self.assertEqual(row["hasArticle"], "true")
        self.assertEqual(row["articleFile"], "Test-Export-Programme.md")
        self.assertEqual(row["emailType"], "press_release")
        self._assert_no_writes()


class DriveFlowTests(_Base):
    def test_drive_kit_stage_order(self):
        model = _model(linksFound=["https://drive.google.com/drive/folders/FOLDER123"])
        kit = {
            "mediaKit": [{"name": "Release.docx", "text": ARTICLE}],
            "images": [],
            "originals": [],
            "docImageDetails": [],
            "docHasEmbeddedImage": False,
            "docLogos": False,
            "docPhotos": False,
            "imagesTruncated": False,
        }
        with patch.object(drive_fetch, "fetch_media_kit", return_value=kit), \
             patch.object(drive_fetch, "format_media_kit", return_value=""), \
             patch.object(drive_fetch, "pick_release_doc", return_value=kit["mediaKit"][0]):
            row, stages = self._run(model)
        self.assertEqual(stages, [
            "decide", "load_attachments", "fetch", "collect",
            "extract", "logo_scan", "gallery", "verify", "tokens", "archive",
            "assets", "report", "filter",
        ])
        self.assertEqual(row["hasArticle"], "true")
        self._assert_no_writes()


class LibraryUpdateFlowTests(_Base):
    def test_library_update_returns_early(self):
        model = _model(subject="New logo and building photographs")
        hit = {"brand": "BPMB", "confidence": "high",
               "files": {"logo.png": b"\x89PNG\r\n\x1a\n"}, "reason": "test"}
        with patch.object(library_update, "classify", return_value=hit):
            row, stages = self._run(model)
        self.assertEqual(stages, [
            "decide", "load_attachments", "collect", "extract",
            "logo_scan", "library_update",
        ])
        self.assertEqual(row["emailType"], "library_update")
        self.assertEqual(row["hasArticle"], "false")
        self.assertEqual(row["readyToFilter"], "false")
        self._assert_no_writes()


if __name__ == "__main__":
    unittest.main()

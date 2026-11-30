"""T-058: complete link/image inventory — collectors, rows and storage.

Run: python3 -m unittest tests.test_asset_collect -v
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from msme import config, db
from msme.receive import asset_collect, normalize
from msme.receive.workflow_lab import _png

HTML = """
<a href="https://brand.com/release">Read the release</a>
<a href="mailto:press@brand.com">Email us</a>
<a href="tel:+60312345678">Call us</a>
<a href="https://s6zik.mjt.lu/lnk/AAA/aHR0cHM6Ly9kcml2ZS5nb29nbGUuY29tL2RyaXZlL2ZvbGRlcnMvMQ">Press kit</a>
<a href="https://linkedin.com/company/brand">LinkedIn</a>
<a href="https://brand.com/unsubscribe">Unsubscribe</a>
<a href="#top">Top</a>
"""


class LinkCollectorTests(unittest.TestCase):
    def test_every_kind_is_captured(self):
        model = {"bodyHtml": HTML, "bodyText": "Contact press@brand.com or +603 1234 5678.",
                 "linksFound": [], "linkTexts": {}, "linkResolutions": {}}
        rows = normalize.collect_links(model)
        kinds = {(r["link_type"], r["link_role"]) for r in rows}
        self.assertIn(("http", "web"), kinds)
        self.assertIn(("mailto", "other"), kinds)
        self.assertIn(("tel", "other"), kinds)
        self.assertIn(("email", "other"), kinds)
        self.assertIn(("phone", "other"), kinds)
        self.assertIn(("http", "social"), kinds)
        self.assertIn(("http", "unsubscribe"), kinds)
        self.assertIn(("anchor", "other"), kinds)

    def test_tracker_is_decoded_to_drive(self):
        model = {"bodyHtml": HTML, "bodyText": "", "linksFound": [],
                 "linkTexts": {}, "linkResolutions": {}}
        rows = normalize.collect_links(model)
        tracker = next(r for r in rows if r["is_tracker"])
        self.assertEqual(tracker["link_role"], "drive")
        self.assertTrue(tracker["resolved"])
        self.assertIn("drive.google.com", tracker["final_url"])

    def test_plain_email_and_phone_get_placement(self):
        model = {"bodyHtml": "", "bodyText": "Contact press@brand.com or call +60312345678.",
                 "linksFound": [], "linkTexts": {}, "linkResolutions": {}}
        rows = normalize.collect_links(model)
        email = next(r for r in rows if r["link_type"] == "email")
        phone = next(r for r in rows if r["link_type"] == "phone")
        self.assertTrue(email["place_zone"])
        self.assertEqual(email["place_align"], "flow")
        self.assertTrue(phone["place_zone"])
        self.assertEqual(phone["place_align"], "flow")

    def test_resolution_map_is_used(self):
        model = {"bodyHtml": '<a href="https://go.brand.com/kit">Kit</a>',
                 "bodyText": "", "linksFound": [],
                 "linkTexts": {}, "linkResolutions": {
                     "https://go.brand.com/kit": "https://drive.google.com/drive/folders/1AbC"}}
        rows = normalize.collect_links(model)
        self.assertEqual(rows[0]["final_url"], "https://drive.google.com/drive/folders/1AbC")
        self.assertEqual(rows[0]["link_role"], "drive")


class ImageCollectorTests(unittest.TestCase):
    def test_every_image_is_captured(self):
        logo = _png(250, 87)
        html = (
            '<img src="https://x.com/hero.jpg" width="4000" height="3000">'
            '<img src="cid:logo1">'
            '<img src="https://x.com/1x1.gif" width="1" height="1">'
            '<img src="data:image/png;base64,AAAA" width="10" height="10">'
        )
        model = {"bodyHtml": html, "inlineImages": {"logo1": logo}}
        rows = normalize.collect_images(model)
        self.assertEqual(len(rows), 4)
        hero = next(r for r in rows if r["name"] == "hero.jpg")
        self.assertEqual(hero["kind"], "photo")
        self.assertTrue(hero["usable"])
        cid = next(r for r in rows if r["cid"] == "logo1")
        self.assertEqual(cid["cid"], "logo1")
        self.assertTrue(cid["sha1"])
        tiny = next(r for r in rows if "1x1" in r["src"])
        self.assertEqual(tiny["reason"], "tracker")
        self.assertFalse(tiny["usable"])
        data = next(r for r in rows if r["src"].startswith("data:"))
        self.assertFalse(data["usable"])


class AssetRowTests(unittest.TestCase):
    def test_rows_from_map_skips_non_images(self):
        rows = asset_collect.rows_from_map(
            {"logo.png": _png(250, 87), "release.docx": b"PK\x03\x04"}, "attachment")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "logo")
        self.assertTrue(rows[0]["usable"])

    def test_rows_from_docs_keeps_header_and_body(self):
        rows = asset_collect.rows_from_docs([{
            "file": "release.docx", "images": [
                {"name": "image1.png", "width": 80, "height": 77, "kind": "logo",
                 "location": "header"},
                {"name": "image2.png", "width": 1414, "height": 2000, "kind": "photo",
                 "location": "body"}]}])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["place_zone"], "header")
        self.assertEqual(rows[1]["kind"], "photo")

    def test_merge_dedupes(self):
        img = _png(250, 87)
        a = asset_collect.rows_from_map({"logo.png": img}, "attachment")
        b = asset_collect.rows_from_map({"logo.png": img}, "attachment")
        self.assertEqual(len(asset_collect.merge(a, b)), 1)


class StorageTests(unittest.TestCase):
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

    def test_all_links_do_not_touch_picked(self):
        all_rows = normalize.collect_links({
            "bodyHtml": '<a href="https://brand.com/release">Read</a>',
            "bodyText": "", "linksFound": [], "linkTexts": {}, "linkResolutions": {}})
        db.save_email_link_index("m1", None, all_rows)
        db.save_email_link(1, "m1", "S", {
            "linkType": "report", "url": "https://wearesocial.com/digital-2027"})
        self.assertEqual(len(db.list_email_links("m1", scope="all")), 1)
        self.assertEqual(len(db.list_email_links("m1")), 1)          # picked default
        self.assertEqual(db.primary_links("m1")["report"],
                         "https://wearesocial.com/digital-2027")

    def test_attach_checklist_and_replace_all(self):
        rows = normalize.collect_links({
            "bodyHtml": '<a href="https://brand.com/release">Read</a>',
            "bodyText": "", "linksFound": [], "linkTexts": {}, "linkResolutions": {}})
        db.save_email_link_index("m1", None, rows)
        db.attach_assets_to_checklist("m1", 7)
        self.assertEqual(db.list_email_links("m1", scope="all")[0]["checklist_id"], 7)
        db.save_email_link_index("m1", 7, [])
        self.assertEqual(db.list_email_links("m1", scope="all"), [])

    def test_all_images_do_not_touch_curated(self):
        img = asset_collect.rows_from_map({"logo.png": _png(250, 87)}, "attachment")[0]
        db.save_email_image_index("m2", None, [img])
        db.save_email_media(5, "m2", [img])
        self.assertEqual(len(db.list_email_media("m2", scope="all")), 1)
        self.assertEqual(len(db.list_email_media("m2", scope="picked")), 1)
        db.save_email_image_index("m2", None, [])
        self.assertEqual(db.list_email_media("m2", scope="all"), [])
        self.assertEqual(len(db.list_email_media("m2", scope="picked")), 1)  # curated survives

    def test_api_masks_tracker_and_lists_all(self):
        from msme.receive import dashboard
        rows = normalize.collect_links({
            "bodyHtml": ('<a href="https://s6zik.mjt.lu/lnk/AAA/'
                         'aHR0cHM6Ly9kcml2ZS5nb29nbGUuY29tL2RyaXZlL2ZvbGRlcnMvMQ">Kit</a>'),
            "bodyText": "", "linksFound": [], "linkTexts": {}, "linkResolutions": {}})
        db.save_email_link_index("m9", None, rows)
        out = dashboard.api_editor_links("m9", scope="all")
        self.assertEqual(out["count"], 1)
        self.assertIn("…", out["items"][0]["raw_url_preview"])
        self.assertNotIn("aHR0c", out["items"][0]["raw_url_preview"])
        self.assertIn("drive.google.com", out["items"][0]["final_url"])

    def test_media_count_counts_stored_all(self):
        db.save_checklist({"subject": "S", "messageId": "m10"})
        img = asset_collect.rows_from_map({"a.png": _png(250, 87)}, "attachment")[0]
        db.save_email_image_index("m10", 1, [img])
        db.save_email_media(1, "m10", [img])
        row = [r for r in db.list_checklist() if r.get("messageId") == "m10"][0]
        self.assertEqual(row["mediaCount"], 1)


if __name__ == "__main__":
    unittest.main()

"""D53/D54: structural placement for images and links (where in the email).

Run: python3 -m unittest tests.test_image_placement -v
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from msme import config, db
from msme.receive import media_index, normalize, placement
from msme.receive.workflow_lab import _png

PAD = "<p>" + ("Lorem ipsum dolor sit amet. " * 80) + "</p>"
HTML = (
    '<html><body>'
    '<header><img src="https://x/logo.png" alt="Logo"></header>'
    + PAD +
    '<h2>Dining options</h2>'
    '<table><tr>'
    '<td><img src="https://x/a.jpg"><br>Teppanyaki IZUMIZAKI</td>'
    '<td><img src="https://x/b.jpg"><br>Steak House ORIENTAL</td>'
    '<td><img src="https://x/c.jpg"><br>Kobe Beef Stew</td>'
    '</tr></table>'
    '<ul><li><a href="https://ex.com/report">Read the report</a></li></ul>'
    + PAD +
    '<footer><a href="https://ex.com/unsubscribe">Unsubscribe</a>'
    '<img src="https://x/footer.png"></footer>'
    '</body></html>'
)
TEXT = "Read the report https://bit.ly/4k67EbF"


class ImagePlacementTests(unittest.TestCase):
    def test_zones_alignment_and_container(self):
        pmap = placement.image_map(HTML)
        logo = pmap["https://x/logo.png"]
        self.assertEqual(logo["place_zone"], "header")
        self.assertEqual(logo["place_container"], "header")
        self.assertEqual(logo["place_align"], "center")

        middle = pmap["https://x/a.jpg"]
        self.assertEqual(middle["place_zone"], "middle")
        self.assertEqual(middle["place_align"], "left")
        self.assertEqual(middle["place_container"], "table r1c1")
        self.assertEqual(middle["place_near_text"], "Teppanyaki IZUMIZAKI")
        self.assertEqual(middle["place_section"], "Dining options")

        footer = pmap["https://x/footer.png"]
        self.assertEqual(footer["place_zone"], "footer")
        self.assertEqual(footer["place_container"], "footer")

    def test_three_columns_share_zone_and_split_alignment(self):
        pmap = placement.image_map(HTML)
        a, b, c = (pmap["https://x/a.jpg"], pmap["https://x/b.jpg"],
                   pmap["https://x/c.jpg"])
        self.assertEqual({a["place_zone"], b["place_zone"], c["place_zone"]}, {"middle"})
        self.assertEqual(a["place_align"], "left")
        self.assertEqual(b["place_align"], "center")
        self.assertEqual(c["place_align"], "right")
        self.assertEqual([a["place_container"], b["place_container"], c["place_container"]],
                         ["table r1c1", "table r1c2", "table r1c3"])
        self.assertEqual([a["place_index"], b["place_index"], c["place_index"]], [2, 3, 4])
        self.assertEqual(a["place_total"], 5)
        self.assertEqual(a["place_confidence"], "high")

    def test_single_cell_stack_uses_each_image_offset(self):
        html = ('<table><tr><td>'
                '<img src="https://x/one.jpg"><h2>Section A</h2>'
                + PAD +
                '<img src="https://x/two.jpg">' + PAD +
                '</td></tr></table>')
        pmap = placement.image_map(html)
        one, two = pmap["https://x/one.jpg"], pmap["https://x/two.jpg"]
        self.assertEqual(one["place_container"], "table r1c1")
        self.assertEqual(two["place_container"], "table r1c1")
        self.assertLess(one["place_ratio"], two["place_ratio"])
        self.assertNotEqual(one["place_zone"], two["place_zone"])
        self.assertIn(one["place_zone"], ("header", "top"))
        self.assertIn(two["place_zone"], ("middle", "bottom"))
        self.assertEqual(two["place_section"], "Section A")

    def test_tracker_alt_and_default_conflict(self):
        pmap = placement.image_map(
            '<p style="text-align:right"><img src="https://x/r.jpg" alt="Right icon"></p>')
        self.assertEqual(pmap["https://x/r.jpg"]["place_align"], "right")
        self.assertEqual(pmap["https://x/r.jpg"]["place_near_text"], "Right icon")


class LinkPlacementTests(unittest.TestCase):
    def test_anchor_and_text_links(self):
        lmap = placement.link_map(HTML, TEXT)
        report = lmap["https://ex.com/report"]
        self.assertEqual(report["place_container"], "list item")
        self.assertEqual(report["place_near_text"], "Read the report")

        unsubscribe = lmap["https://ex.com/unsubscribe"]
        self.assertEqual(unsubscribe["place_zone"], "footer")
        self.assertEqual(unsubscribe["place_container"], "footer")

        text = lmap["https://bit.ly/4k67EbF"]
        self.assertEqual(text["place_align"], "flow")
        self.assertIn("4k67EbF", text["place_near_text"])

    def test_resolved_only_default(self):
        place = placement.resolved()
        self.assertEqual(place["place_zone"], "resolved")
        self.assertEqual(place["place_confidence"], "low")


class CollectorWiringTests(unittest.TestCase):
    def test_collect_images_carries_placement(self):
        rows = normalize.collect_images({"bodyHtml": HTML, "inlineImages": {}})
        a = next(r for r in rows if r["src"].endswith("/a.jpg"))
        self.assertEqual(a["place_zone"], "middle")
        self.assertEqual(a["place_align"], "left")

    def test_collect_links_carries_placement(self):
        rows = normalize.collect_links({
            "bodyHtml": HTML, "bodyText": TEXT, "linksFound": [],
            "linkTexts": {}, "linkResolutions": {}})
        report = next(r for r in rows if r["raw_url"] == "https://ex.com/report")
        self.assertEqual(report["place_container"], "list item")
        self.assertEqual(report["place_total"], len(rows))


class StorageRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [
            patch.object(config, "SQLITE_PATH", str(Path(self.tmp.name) / "t.sqlite3")),
            patch.object(config, "BODY_LOGO_MIN_DIM", 200),
        ]
        for p in self.patches:
            p.start()
        db.init_db()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_email_media_placement_roundtrip(self):
        place = placement.image_map(HTML)["https://x/a.jpg"]
        rows = media_index.build_rows(
            [({"bodyphoto-1.jpg": _png(800, 600)}, "body", "photo")],
            place_map={"bodyphoto-1.jpg": place})
        db.save_email_media(1, "m-1", rows)
        got = db.list_email_media("m-1", scope="picked")[0]
        self.assertEqual(got["place_zone"], "middle")
        self.assertEqual(got["place_align"], "left")
        self.assertEqual(got["place_container"], "table r1c1")
        self.assertEqual(got["place_section"], "Dining options")

        image_rows = normalize.collect_images({"bodyHtml": HTML, "inlineImages": {}})
        db.save_email_image_index("m-1", 1, image_rows)
        got_all = db.list_email_media("m-1", scope="all")
        self.assertTrue(any(r["place_zone"] == "header" for r in got_all))

    def test_email_links_placement_roundtrip(self):
        rows = normalize.collect_links({
            "bodyHtml": HTML, "bodyText": TEXT, "linksFound": [],
            "linkTexts": {}, "linkResolutions": {}})
        db.save_email_link_index("m-2", None, rows)
        got = db.list_email_links("m-2", scope="all")
        report = next(r for r in got if r["raw_url"] == "https://ex.com/report")
        self.assertEqual(report["place_container"], "list item")
        self.assertEqual(report["place_near_text"], "Read the report")

    def test_picked_report_link_has_placement(self):
        db.save_email_link(1, "m-3", "S", {
            "linkType": "report", "url": "https://a.com/report"})
        got = db.list_email_links("m-3")[0]
        self.assertEqual(got["place_zone"], "report")
        self.assertEqual(got["place_container"], "report link")


if __name__ == "__main__":
    unittest.main()

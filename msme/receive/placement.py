# =============================================================================
# FILE HEADER
# file    : msme/receive/placement.py
# role    : Receive — where an image/link sits in the email body (D53/D54)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : parse the HTML body once and return a structural placement for every
#           image and link: order, vertical zone (header/top/middle/bottom/footer),
#           horizontal alignment (left/center/right/flow), container (body,
#           table rXcY, list, header, footer, signature), nearest heading and
#           nearby/caption text, with a confidence.
# pages   : n/a (the editor/repurpose read the stored email_image/email_links rows)
# calls   : stdlib html.parser + re
# called  : msme/receive/normalize.py (collect_images, collect_links)
# amend   : parsing only, no network. Heuristics are deterministic. Two synthetic
#           layouts are asserted in tests/test_image_placement.py.
# =============================================================================
"""Structural placement for images and links in an email body.

Example:
    pmap = placement.image_map('<header><img src="https://x/logo.png"></header>'
                               '<table><tr><td><img src="https://x/a.jpg"></td>'
                               '<td><img src="https://x/b.jpg"></td></tr></table>')
    pmap["https://x/a.jpg"]["place_zone"]       # -> "top"
    pmap["https://x/a.jpg"]["place_align"]      # -> "left"
    pmap["https://x/a.jpg"]["place_container"]  # -> "table r1c1"

The body is not a rendered page: values describe HTML structure, not pixels. A
single centred column with no explicit alignment reports "center"/"low".
"""
import html as _html
import re
from html.parser import HTMLParser

# Vertical zone boundaries as a fraction of the body HTML (D53).
ZONE_HEADER = 0.12
ZONE_TOP = 0.40
ZONE_MIDDLE = 0.62
ZONE_BOTTOM = 0.88

_BLOCK_TAGS = {"p", "td", "th", "div", "li", "h1", "h2", "h3", "h4", "tr", "table"}
_HEADING_TAGS = {"h1", "h2", "h3", "h4"}
_TABLE_TAGS = {"table", "tbody", "thead", "tfoot"}
_BG_RE = re.compile(r"background-image\s*:\s*url\(([^)]+)\)", re.I)
_URL_RE = re.compile(r'(?:https?://|www\.)[^\s<>"\']+', re.I)
_TRAIL = ".,;:)]}"


def _norm(url):
    """Normalize a URL the same way normalize.py does (entity decode + strip)."""
    return _html.unescape((url or "").strip()).rstrip(_TRAIL)


def _text(value):
    return " ".join((value or "").split())


def norm_url(url):
    """Public URL key used to match a parsed row to its placement entry."""
    return _norm(url)


def fields(place):
    """The nine storage columns for one placement dict (safe defaults)."""
    place = place or {}
    return {
        "place_index": place.get("place_index"),
        "place_total": place.get("place_total"),
        "place_ratio": place.get("place_ratio"),
        "place_zone": place.get("place_zone") or "",
        "place_align": place.get("place_align") or "",
        "place_container": place.get("place_container") or "",
        "place_section": place.get("place_section") or "",
        "place_near_text": place.get("place_near_text") or "",
        "place_confidence": place.get("place_confidence") or "",
    }


def linked(source, url=""):
    """Placement for an image/link that came from a link, not the email body."""
    return fields({
        "place_zone": "linked",
        "place_container": f"linked {source or 'source'} {url}".strip(),
        "place_confidence": "high",
    })


def attachment(name):
    return fields({
        "place_zone": "attachment",
        "place_container": f"attachment {name}".strip(),
        "place_confidence": "high",
    })


def document(name, location="", pages=1):
    zone = "document"
    if (location or "").lower() in ("header", "body"):
        zone = (location or "").lower()
    near = f"pages {pages}" if pages and int(pages) > 1 else ""
    return fields({
        "place_zone": zone,
        "place_container": f"document {name}".strip(),
        "place_near_text": near,
        "place_confidence": "high",
    })


def gallery():
    return fields({
        "place_zone": "gallery",
        "place_container": "gallery fallback",
        "place_confidence": "high",
    })


def resolved():
    return fields({
        "place_zone": "resolved",
        "place_container": "resolved tracker target",
        "place_confidence": "low",
    })


def text_link_place(text, start=0, end=0):
    """Placement for a plain-text email/phone/tel/mailto match (P1, D59)."""
    text = text or ""
    ratio = round((start or 0) / float(max(1, len(text))), 4)
    return fields({
        "place_ratio": ratio,
        "place_zone": _zone(ratio),
        "place_align": "flow",
        "place_container": "body",
        "place_section": "",
        "place_near_text": _text(text[max(0, (start or 0) - 60):(end or start or 0) + 60])[:120],
        "place_confidence": "medium",
    })


def default_place(source, name=""):
    """Placement for an image that is not positioned in the body HTML."""
    source = source or ""
    if source == "gallery":
        return gallery()
    if source in ("email_attachment", "attachment"):
        return attachment(name)
    if source == "doc_embed":
        return document(name)
    if source == "body":
        return {}
    return linked(source)


def _zone(ratio, in_header=False, in_footer=False):
    if in_header:
        return "header"
    if in_footer:
        return "footer"
    if ratio is None:
        return ""
    if ratio < ZONE_HEADER:
        return "header"
    if ratio < ZONE_TOP:
        return "top"
    if ratio < ZONE_MIDDLE:
        return "middle"
    if ratio < ZONE_BOTTOM:
        return "bottom"
    return "footer"


def _style_align(attrs):
    """left/center/right from align attributes or inline style, else ''."""
    align = (attrs.get("align") or "").strip().lower()
    if align in ("left", "right", "center"):
        return align
    style = (attrs.get("style") or "").lower().replace(" ", "")
    if "float:left" in style or "text-align:left" in style:
        return "left"
    if "float:right" in style or "text-align:right" in style:
        return "right"
    if "text-align:center" in style:
        return "center"
    if "margin-left:auto" in style and "margin-right:auto" in style:
        return "center"
    return ""


def _cell_align(cell, cells):
    """1/3 buckets from a table cell position (1-based)."""
    if not cell or not cells or cells < 2:
        return ""
    pos = (cell - 1) / float(cells - 1)
    if pos <= 0.34:
        return "left"
    if pos >= 0.66:
        return "right"
    return "center"


class _Walker(HTMLParser):
    """One pass over the body HTML; collects image/link placement events."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.html = html or ""
        self._starts = [0]
        for line in self.html.splitlines(True):
            self._starts.append(self._starts[-1] + len(line))
        self.stack = []                 # open tags: {"tag", "attrs"}
        self.tables = []                # [{"row", "cell", "cells"}]
        self.header_depth = 0
        self.footer_depth = 0
        self.list_depth = 0
        self._li_offsets = []
        self.last_heading = ""
        self._heading_buf = None
        self._blocks = []               # open block frames: {"tag", "parts", "imgs"}
        self.images = []                # image events
        self.links = []                 # anchor events
        self._anchors = []              # open anchor frames: {"event", "parts"}

    # -- position helpers ----------------------------------------------------
    def _offset(self):
        try:
            line, col = self.getpos()
        except Exception:
            return 0
        idx = max(0, (line or 1) - 1)
        base = self._starts[idx] if idx < len(self._starts) else len(self.html)
        return base + (col or 0)

    def _ratio(self, offset):
        return round(offset / float(max(1, len(self.html))), 4)

    def _table_pos(self):
        if not self.tables:
            return 0, 0, 0
        t = self.tables[-1]
        return t["row"], t["cell"], t["cells"]

    def _container(self):
        if self.header_depth:
            return "header"
        if self.footer_depth:
            return "footer"
        for frame in reversed(self.stack):
            blob = (frame["attrs"].get("class", "") + " " +
                    frame["attrs"].get("id", "")).lower()
            if "signature" in blob or re.search(r"\bsig\b", blob):
                return "signature"
        row, cell, _ = self._table_pos()
        if self.tables and row:
            return f"table r{row}c{max(1, cell)}"
        if self.list_depth:
            return "list item"
        return "body"

    def _inherit_align(self):
        """First explicit align/style on an open ancestor, else ''."""
        for frame in reversed(self.stack):
            got = _style_align(frame["attrs"])
            if got:
                return got
        return ""

    def _nearest_cell_align(self):
        """Align/style on the nearest table cell or row (before the cell bucket)."""
        for frame in reversed(self.stack):
            if frame["tag"] in ("td", "th", "tr"):
                return _style_align(frame["attrs"])
        return ""

    def _zone_offset(self, offset):
        """A multi-cell row's own position, so all cells in one row share a zone.

        A single-cell row is a stacked block, not a column layout: use each image's
        own offset so images further down the block get their real zone.
        """
        if self.tables:
            t = self.tables[-1]
            if t.get("row") and int(t.get("cells") or 0) > 1:
                return t.get("row_offset", offset)
        if self._li_offsets:
            return self._li_offsets[-1]
        return offset

    def _place(self, attrs, offset, source_tag=""):
        ratio = self._ratio(self._zone_offset(offset))
        align = _style_align(attrs)
        confidence = "high" if align else ""
        if not align:
            align = self._nearest_cell_align()
            if align:
                confidence = "high"
        if not align:
            _row, cell, cells = self._table_pos()
            align = _cell_align(cell, cells)
            if align:
                confidence = "high"
        if not align:
            align = self._inherit_align()
            if align:
                confidence = "medium"
        if not align:
            align = "center"
            confidence = "low"
        if (self.header_depth or self.footer_depth) and confidence == "low":
            confidence = "high"
        return {
            "place_ratio": ratio,
            "place_zone": _zone(ratio, bool(self.header_depth), bool(self.footer_depth)),
            "place_align": align,
            "place_container": self._container() or source_tag,
            "place_section": self.last_heading,
            "place_near_text": "",
            "place_confidence": confidence,
        }

    # -- parser callbacks ----------------------------------------------------
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        frame = {"tag": tag, "attrs": dict(attrs)}
        if tag in ("header",):
            self.header_depth += 1
        elif tag in ("footer",):
            self.footer_depth += 1
        elif tag in ("ul", "ol"):
            self.list_depth += 1
        elif tag == "li":
            self._li_offsets.append(self._offset())
        elif tag in ("table",):
            self.tables.append({"row": 0, "cell": 0, "cells": 0, "row_offset": 0})
        elif tag == "tr":
            if self.tables:
                self.tables[-1]["row"] += 1
                self.tables[-1]["cell"] = 0
                self.tables[-1]["row_offset"] = self._offset()
                # Count the whole row now, so a cell knows the real denominator.
                tail = self.html[self._offset():]
                end = tail.lower().find("</tr>")
                row_html = tail[:end] if end >= 0 else tail[:5000]
                n = len(re.findall(r"<(?:td|th)\b", row_html, re.I))
                self.tables[-1]["cells"] = max(1, n)
        elif tag in ("td", "th"):
            if self.tables:
                self.tables[-1]["cell"] += 1
                self.tables[-1]["cells"] = max(self.tables[-1]["cells"],
                                               self.tables[-1]["cell"])
        if tag in _HEADING_TAGS:
            self._heading_buf = []
        self.stack.append(frame)
        if tag in _BLOCK_TAGS:
            self._blocks.append({"tag": tag, "parts": [], "imgs": []})

        if tag == "img":
            self._image(frame["attrs"])
        elif tag == "a":
            href = (frame["attrs"].get("href") or "").strip()
            if href and not href.lower().startswith(("javascript:", "#")):
                place = self._place(frame["attrs"], self._offset(), "link")
                event = {"raw": _html.unescape(href).strip(),
                         "place": place, "anchor": ""}
                self.links.append(event)
                self._anchors.append({"event": event, "parts": []})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("header",):
            self.header_depth = max(0, self.header_depth - 1)
        elif tag in ("footer",):
            self.footer_depth = max(0, self.footer_depth - 1)
        elif tag in ("ul", "ol"):
            self.list_depth = max(0, self.list_depth - 1)
        elif tag == "li":
            if self._li_offsets:
                self._li_offsets.pop()
        elif tag == "table":
            if self.tables:
                self.tables.pop()
        if tag in _HEADING_TAGS and self._heading_buf is not None:
            heading = _text("".join(self._heading_buf))[:80]
            if heading:
                self.last_heading = heading
            self._heading_buf = None
        if tag == "a" and self._anchors:
            frame = self._anchors.pop()
            anchor = _text("".join(frame["parts"]))[:120]
            frame["event"]["anchor"] = anchor
            frame["event"]["place"]["place_near_text"] = anchor
        if tag in _BLOCK_TAGS and self._blocks:
            frame = self._blocks.pop()
            after_all = _text("".join(frame["parts"]))
            for ev in frame["imgs"]:
                base = ev["place"].get("place_near_text") or ""
                if not base:
                    ev["place"]["place_near_text"] = after_all[:120]
        # pop the matching tag (tolerate stray end tags)
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx]["tag"] == tag:
                del self.stack[idx:]
                break

    def handle_data(self, data):
        if not data:
            return
        if self._heading_buf is not None:
            self._heading_buf.append(data)
        if self._blocks:
            self._blocks[-1]["parts"].append(data)
        if self._anchors:
            self._anchors[-1]["parts"].append(data)

    # -- event builders ------------------------------------------------------
    def _image(self, attrs):
        urls = []
        src = attrs.get("src") or attrs.get("data-src") or ""
        if src:
            urls.append(_html.unescape(src).strip())
        for cand in re.split(r",\s*", attrs.get("srcset") or ""):
            u = cand.strip().split(" ")[0]
            if u:
                urls.append(_html.unescape(u).strip())
        if not urls:
            return
        place = self._place(attrs, self._offset(), "body")
        place["place_near_text"] = _text(attrs.get("alt") or attrs.get("title") or "")[:120]
        event = {"urls": urls, "place": place}
        self.images.append(event)
        if self._blocks:
            self._blocks[-1]["imgs"].append(event)

    # -- maps ----------------------------------------------------------------
    def image_map(self):
        # CSS background-image occurrences are images too (appended after <img>).
        css = []
        for m in _BG_RE.finditer(self.html):
            url = m.group(1).strip().strip("'\"")
            if not url:
                continue
            ratio = self._ratio(m.start())
            css.append({"url": url, "place": {
                "place_ratio": ratio,
                "place_zone": _zone(ratio),
                "place_align": "center",
                "place_container": "css background",
                "place_section": "",
                "place_near_text": "",
                "place_confidence": "medium",
            }})
        total = len(self.images) + len(css)
        out = {}
        for i, ev in enumerate(self.images, 1):
            ev["place"]["place_index"] = i
            ev["place"]["place_total"] = total
            for u in ev["urls"]:
                out.setdefault(_norm(u), ev["place"])
        for j, ev in enumerate(css, len(self.images) + 1):
            ev["place"]["place_index"] = j
            ev["place"]["place_total"] = total
            out.setdefault(_norm(ev["url"]), ev["place"])
        return out

    def link_map(self, text=""):
        out = {}
        total = len(self.links)
        extra = []
        seen = set()
        for ev in self.links:
            seen.add(_norm(ev["raw"]))
        for m in _URL_RE.finditer(text or ""):
            raw = m.group(0).rstrip(_TRAIL)
            if raw.lower().startswith("www."):
                raw = "https://" + raw
            key = _norm(raw)
            if key in seen:
                continue
            seen.add(key)
            ratio = round(m.start() / float(max(1, len(text))), 4)
            extra.append((key, {
                "place_ratio": ratio,
                "place_zone": _zone(ratio),
                "place_align": "flow",
                "place_container": "body",
                "place_section": "",
                "place_near_text": _text(text[max(0, m.start() - 60):m.end() + 60])[:120],
                "place_confidence": "medium",
            }))
        total += len(extra)
        for i, ev in enumerate(self.links, 1):
            ev["place"]["place_index"] = i
            ev["place"]["place_total"] = total
            out.setdefault(_norm(ev["raw"]), ev["place"])
        for j, (key, place) in enumerate(extra, len(self.links) + 1):
            place["place_index"] = j
            place["place_total"] = total
            out.setdefault(key, place)
        return out


def image_map(html):
    """URL -> placement dict for every image occurrence in the body HTML."""
    walker = _Walker(html)
    walker.feed(html or "")
    walker.close()
    return walker.image_map()


def link_map(html, text=""):
    """URL -> placement dict for every link occurrence in the body."""
    walker = _Walker(html)
    walker.feed(html or "")
    walker.close()
    return walker.link_map(text or "")

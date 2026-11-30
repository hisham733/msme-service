# =============================================================================
# FILE HEADER
# file    : msme/receive/normalize.py
# role    : Receive — Gmail message -> email model
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : parse subject/from/date/body, attachment inventory, links and remote body-image URLs; build
#           cleanBody (strip cover/disclaimer)
#           and resolve short/branded/tracker links to reveal hidden Drive folders.
# pages   : n/a
# calls   : gmail (decode helpers), urllib, re, html
# called  : pipeline.py
# amend   : cleanBody rules feed decide/extract; URL resolution is capped at 8 (network cost) — change deliberately.
#           Test: run one email and inspect the normalize stage detail
# =============================================================================
"""Normalize a Gmail message into the email model used by the pipeline.

Ports the n8n 'Filter & Normalize' node: subject/from/fromEmail/date/bodyText,
plus an attachment inventory (names/types/sizes) and links found in the body.

The result (`email model`) is what every later stage reads from.

Example model:
    {
      "from": "Editor MSME <editor@malaysiasme.com.my>",
      "fromName": "Editor MSME",
      "fromEmail": "editor@malaysiasme.com.my",
      "subject": "Fwd: [PRESS RELEASE] MALAYSIA'S EXPORTS...",
      "threadId": "1a0c6a780d5e67d8",
      "messageId": "1a0c6a780d5e67d8",
      "date": "Tue, 22 Sep 2026 10:30:00 +0800",
      "bodyText": "<full raw body>",
      "cleanBody": "<body minus cover/disclaimer/forwarders>",
      "attachments": [
        {"filename": "EN_RELEASE.docx", "mimeType": "...", "size": 12345, "attachmentId": "..."}
      ],
      "linksFound": ["https://drive.google.com/drive/folders/abc123..."],
      "bodyImageUrls": ["https://imagedelivery.net/.../public"],
      "rawEmail": "Subject: ...\nFrom: ...\n\n<full body>",
      "cleanRawEmail": "Subject: ...\nFrom: ...\n\n<cleaned body>",
    }
"""
import base64
import hashlib
import html as _html
import re
import urllib.parse
import urllib.request

from msme import config
from msme.receive import gmail


def _extract_address(v):
    """Pull just the email address out of a header like 'Name <a@b.com>'."""
    if not v:
        return ""
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", str(v))
    return m.group(0) if m else ""


def _display_name(v):
    """Strip angle-brackets/quotes from a From header to get the name only."""
    if v is None:
        return ""
    return re.sub(r"<[^>]*>", "", str(v)).replace('"', "").strip()


def _plain_text(html):
    """Convert an HTML email body to readable plain text (block→newline)."""
    t = re.sub(r"<style[\s\S]*?</style>", " ", html)
    t = re.sub(r"<script[\s\S]*?</script>", " ", t)
    t = re.sub(r"<br\s*/?>|</p>|</div>|</tr>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;", " ", t)
    t = re.sub(r"&amp;", "&", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


# ESP click-tracker hosts whose destination is NOT encoded in the URL and must
# be resolved by following the redirect (Campaign Monitor, SendGrid, Mailchimp…).
_TRACKER_HOSTS = (
    "cmail20.com", "createsend.com", "mjt.lu", "sendgrid.net", "mailchi.mp",
    "list-manage.com", "hubspotlinks.com", "hubspotemail.net", "exct.net",
    "sparkpostmail.com", "mailgun.org", "rs6.net", "clickdimensions.com",
)


# Browser-like headers: many brand/press-kit sites return 403 to bot UAs but
# hand a normal browser a redirect (e.g. go.mercedes-benz.com -> Drive folder).
_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.4 Safari/605.1.15"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


def _resolve_redirect(url, timeout=6):
    """Follow a link's redirect chain and return the FINAL url (or None).

    Works for ESP click-trackers AND branded/short links (e.g. a Mercedes
    press-kit short link that 307s to a Google Drive folder). urllib follows
    redirects automatically, so `geturl()` is the real destination. Tries GET
    first (some brand sites 403 on HEAD but answer a browser-like GET). Fail-safe:
    None on error.
    """
    for method in ("GET", "HEAD"):
        try:
            req = urllib.request.Request(url, method=method, headers=_BROWSER_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.geturl()
        except Exception:
            continue
    return None


def _decode_tracking_url(url):
    """Unwrap an email-service click-tracker into the real destination URL.

    Many ESPs (Mailjet `*.mjt.lu`, SendGrid, etc.) wrap every link in a
    redirect whose FINAL path segment is base64url of the real target. A
    Google Drive media-kit link is often hidden this way, so the raw body has
    no literal `drive.google.com/...` string and downstream link detection
    misses it. Returns the decoded http(s) URL, or None.

    Example:
        _decode_tracking_url("https://s6zik.mjt.lu/lnk/AAA/.../aHR0cHM6Ly9kcml2ZS5nb29nbGUuY29tL2RyaXZlL2ZvbGRlcnMvMXhP...")
        -> "https://drive.google.com/drive/folders/1xO8..."
    """
    try:
        seg = url.split("?")[0].rstrip("/").split("/")[-1]
        if len(seg) < 8:
            return None
        pad = "=" * (-len(seg) % 4)
        decoded = base64.urlsafe_b64decode(seg + pad).decode("utf-8", "ignore")
        if decoded.startswith(("http://", "https://")):
            return decoded
    except Exception:
        return None
    return None


def _clean_body(body):
    """Return a trimmed body for the AI: strip cover note, disclaimer, forward
    carrier headers, SendGrid/link-tracker URLs and social footers.

    Keeps the article portion (from the first real headline/dateline onward).
    The archived files use the FULL body; only the AI prompt input is cleaned.

    Example:
        _clean_body("Hi Isabel,\nPlease repurpose and publish.\n\n"
                    "---------- Forwarded message ---------\nFrom: X\n"
                    "[PRESS RELEASE] COMPANY LAUNCHES...\n\nDisclaimer: ...")
        -> "COMPANY LAUNCHES..."
    """
    if not body:
        return ""
    text = body
    # 1) Drop the MSME cover note + disclaimer up to the first forward marker,
    #    and drop the marker line itself.
    idx = text.find("---------- Forwarded message ---------")
    if idx != -1:
        text = text[idx + len("---------- Forwarded message ---------"):]
    # 2) Drop disclaimer/cover blocks that may appear again (line-by-line filter).
    lines = text.split("\n")
    out = []
    skip = False
    for ln in lines:
        s = ln.strip()
        low = s.lower()
        # skip disclaimer block
        if low.startswith("disclaimer:"):
            skip = True
            continue
        if skip:
            if low.startswith(("this e-mail", "this email", "if you are not", "opinions, conclusions")):
                continue
            skip = False
        # skip carrier header lines within a forward block
        if low in ("from:", "date:", "subject:", "to:", "cc:", "best regards,") or low.startswith(
            ("from: ", "date: ", "subject: ", "to: ", "cc: ")
        ):
            continue
        # skip link-tracker / social footer URLs
        if "sendgrid.net/ls/click" in low or low.startswith(("http://", "https://")):
            continue
        # skip "please repurpose and publish" cover line
        if low == "please repurpose and publish." or low == "hi isabel,":
            continue
        # skip short orphaned fragments (< 12 chars) that are just header residue
        if len(s) < 12 and not s.endswith("."):
            continue
        out.append(ln)
    cleaned = "\n".join(out)
    # collapse 3+ blank lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


# <img> URLs that are almost always tracking pixels / spacers / signature logos.
_IMG_SKIP_HINTS = ("/wf/open", "open?", "pixel", "beacon", "spacer", "1x1", "transparent",
                   "/mail-sig/", "signature")


def _image_urls(html):
    """Unique remote <img src> URLs from the HTML body (cap 12).

    Only http(s) — `cid:` (inline attachments) and `data:` are not remote
    images. Tracking pixels, spacers, signature logos and images declared small
    in the tag (`width`/`height` attributes) are dropped here; the real photo
    test happens after download in pipeline (`extract._kind_from_bytes`).

    Example:
        _image_urls('<img src="https://imagedelivery.net/.../public">')
        -> ["https://imagedelivery.net/.../public"]
        _image_urls('<img width="96" height="41" src=".../mail-sig/...">')
        -> []
    """
    out = []
    for tag in re.findall(r"<img\b[^>]*>", html or "", re.I):
        m = re.search(r"""src=["']([^"']+)["']""", tag, re.I)
        if not m:
            continue
        u = _html.unescape(m.group(1)).strip()
        if not u.startswith(("http://", "https://")):
            continue
        low = u.lower()
        if any(h in low for h in _IMG_SKIP_HINTS):
            continue
        # Display-size hint in the tag (a signature logo can be a big file, so
        # the bytes alone would look like a photo).
        w = re.search(r"""\bwidth=["']?(\d+)""", tag, re.I)
        h = re.search(r"""\bheight=["']?(\d+)""", tag, re.I)
        if w and h and (int(w.group(1)) <= 150 or int(h.group(1)) <= 60):
            continue
        if u not in out:
            out.append(u)
        if len(out) >= int(getattr(config, "MAX_BODY_IMAGES", 12) or 12):
            break
    return out


# --- T-058: complete link/image inventory (no network, parse only) -----------

_SOCIAL_HOSTS = (
    "facebook.com", "twitter.com", "x.com", "linkedin.com", "instagram.com",
    "youtube.com", "tiktok.com", "pinterest.com", "wa.me", "whatsapp.com",
)
_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tiff")
_DOC_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx")
_ASSET_HINTS = ("/download/", "press-kit", "presskit", "media-kit", "mediakit",
                "media_outreach", "/asset")
_ARTICLE_HINTS = ("/news/", "/newswire/", "/speech/", "/article", "/press-release",
                  "/press_release", "/media-release", "/media_release", "/story/",
                  "/opinion", "/commentary", "/newsroom/")
_TRACKER_PREFIXES = ("links.", "click.", "track.", "email.", "go.", "mail.", "t.")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"(?<![\w/])\+?\d[\d\s()\-]{7,}\d")


def _url_parts(url):
    try:
        p = urllib.parse.urlparse(url or "")
        return (p.scheme or "").lower(), (p.hostname or "").lower(), (p.path or ""), p
    except Exception:
        return "", "", "", None


def _link_type_of(raw):
    low = (raw or "").strip().lower()
    if low.startswith("mailto:"):
        return "mailto"
    if low.startswith("tel:"):
        return "tel"
    if low.startswith(("http://", "https://", "www.")):
        return "http"
    if low.startswith(("#", "javascript:", "void")):
        return "anchor"
    if _EMAIL_RE.fullmatch((raw or "").strip()):
        return "email"
    if _PHONE_RE.fullmatch((raw or "").strip()):
        return "phone"
    return "other"


def _is_tracker_host(host):
    host = (host or "").lower()
    return bool(any(host == h or host.endswith("." + h) for h in _TRACKER_HOSTS)
                or host.startswith(_TRACKER_PREFIXES))


def _link_role(url, anchor=""):
    """Best-effort role for one link (never used for readiness)."""
    low = (url or "").lower()
    hay = low + " " + (anchor or "").lower()
    scheme, host, path, _ = _url_parts(low)
    if scheme in ("mailto", "tel") or _link_type_of(url) in ("email", "phone", "anchor"):
        return "other"
    if host.endswith("malaysiasme.com.my"):
        return "internal"
    if host in ("drive.google.com", "docs.google.com"):
        return "drive"
    if "1drv.ms" in host or "onedrive.live.com" in host:
        return "onedrive"
    if "box.com" in host:
        return "box"
    if any(h in host for h in _SOCIAL_HOSTS):
        return "social"
    if any(w in hay for w in ("unsubscribe", "preferences", "opt-out", "optout")):
        return "unsubscribe"
    if _is_tracker_host(host):
        return "tracker"
    if path.endswith(_IMAGE_EXT):
        return "image"
    if path.endswith(_DOC_EXT):
        return "document"
    if any(h in hay for h in _ASSET_HINTS):
        return "asset"
    if any(h in path for h in _ARTICLE_HINTS) or "news.cision.com" in host or "mynewsdesk.com" in host:
        return "article"
    return "web"


def _new_link_row(raw, link_type, role, source, anchor="", context="",
                  final_url="", resolved=False, confidence=0.9):
    scheme, host, path, _ = _url_parts(final_url or raw)
    raw_low = (raw or "").lower()
    raw_host = _url_parts(raw)[1]
    low = raw_low
    host_l = host or ""
    return {
        "link_type": link_type or "other",
        "link_role": role or "other",
        "raw_url": raw or "",
        "final_url": final_url or "",
        "scheme": scheme,
        "host": host_l,
        "url_path": path or "",
        "anchor_text": (anchor or "")[:300],
        "context": (context or "")[:300],
        "source": source or "text",
        "is_tracker": bool(_is_tracker_host(raw_host or host_l)
                           or "sendgrid.net/ls/click" in low),
        "is_social": bool(any(h in host_l or h in raw_host for h in _SOCIAL_HOSTS)),
        "is_unsubscribe": bool(any(w in low for w in
                                   ("unsubscribe", "preferences", "opt-out", "optout"))),
        "is_asset": bool(any(h in low for h in _ASSET_HINTS)
                         or path.lower().endswith(_IMAGE_EXT + _DOC_EXT)),
        "resolved": bool(resolved),
        "confidence": confidence,
    }


def collect_links(model):
    """Every link occurrence in the email (http, mailto, tel, email, phone, anchor).

    Parsing only: no network. `linkResolutions` (raw -> final) and the decoded
    tracker target are used when already available from normalize.
    """
    html = model.get("bodyHtml", "") or ""
    text = model.get("bodyText", "") or ""
    resolutions = model.get("linkResolutions") or {}
    link_texts = model.get("linkTexts") or {}
    rows, seen = [], set()
    try:
        from msme.receive import placement
        lmap = placement.link_map(html, text)
    except Exception:
        placement, lmap = None, {}

    def add(raw, link_type=None, source="text", anchor="", context="", confidence=0.9,
            place_hint=None):
        raw = (raw or "").strip().rstrip(".,;:)]}")
        if not raw:
            return
        lt = link_type or _link_type_of(raw)
        if lt == "other" and len(raw) < 4:
            return
        final = resolutions.get(raw, "") or ""
        if lt == "http" and not final:
            decoded = _decode_tracking_url(raw)
            final = decoded or ""
        resolved = bool(final and final != raw)
        role = _link_role(final or raw, anchor)
        key = (lt, raw, role, anchor[:80])
        if key in seen:
            return
        seen.add(key)
        row = _new_link_row(raw, lt, role, source, anchor, context,
                            final_url=final, resolved=resolved,
                            confidence=confidence)
        if place_hint:
            row.update(place_hint)
        elif lmap and placement:
            place = (lmap.get(placement.norm_url(raw))
                     or lmap.get(placement.norm_url(final)))
            if not place and source == "decoded":
                place = placement.resolved()
            row.update(placement.fields(place))
        rows.append(row)

    # 1) anchors (href + visible text)
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        href = _html.unescape(m.group(1) or "").strip()
        anchor = " ".join(re.sub(r"<[^>]+>", " ", m.group(2) or "").split())
        lt = _link_type_of(href)
        add(href, lt, "html_href", anchor, href[:300], 0.95)

    # 2) visible URLs in the text and HTML
    plain = re.sub(r"<[^>]+>", " ", html)
    for m in re.finditer(r'(?:https?://|www\.)[^\s<>"\']+', text + " " + plain, re.I):
        raw = m.group(0)
        if raw.lower().startswith("www."):
            raw = "https://" + raw
        ctx = (text or plain)[max(0, m.start() - 60):m.end() + 60]
        add(raw, "http", "text", "", ctx, 0.8)

    # 3) mailto / tel anywhere
    body = text + " " + plain
    for m in re.finditer(r"mailto:[^\s<>\"']+", body, re.I):
        add(m.group(0), "mailto", "text", "", m.group(0), 0.9,
            placement.text_link_place(body, m.start(), m.end()) if placement else None)
    for m in re.finditer(r"tel:[^\s<>\"']+", body, re.I):
        add(m.group(0), "tel", "text", "", m.group(0), 0.9,
            placement.text_link_place(body, m.start(), m.end()) if placement else None)

    # 4) plain email addresses (skip those inside a URL)
    for m in re.finditer(_EMAIL_RE, text):
        start = m.start()
        prefix = text[max(0, start - 12):start].lower()
        if "http" in prefix or "mailto:" in prefix or "@" in prefix:
            continue
        add(m.group(0), "email", "text", "", text[max(0, start - 50):m.end() + 50], 0.7,
            placement.text_link_place(text, m.start(), m.end()) if placement else None)

    # 5) plain phone numbers (heuristic; 9-15 digits)
    for m in re.finditer(_PHONE_RE, text):
        digits = re.sub(r"\D", "", m.group(0))
        if 9 <= len(digits) <= 15:
            add(m.group(0), "phone", "text", "", text[max(0, m.start() - 50):m.end() + 50], 0.5,
                placement.text_link_place(text, m.start(), m.end()) if placement else None)

    # 6) destinations already resolved by normalize
    for u in model.get("linksFound") or []:
        add(u, "http", "decoded", link_texts.get(u, ""), "", 0.8)

    return rows[:int(getattr(config, "MAX_ALL_LINKS", 1000) or 1000)]


def _image_mime(name, src):
    low = (name or src or "").lower()
    for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg"),
                      (".jpeg", "image/jpeg"), (".gif", "image/gif"),
                      (".webp", "image/webp"), (".bmp", "image/bmp"),
                      (".svg", "image/svg+xml"), (".heic", "image/heic"),
                      (".tiff", "image/tiff")):
        if low.split("?")[0].endswith(ext):
            return mime
    return ""


def _image_kind(name, src, width, height, alt=""):
    low = (name + " " + src + " " + alt).lower()
    if "logo" in low:
        return "logo"
    if width <= 0 or height <= 0:
        return "unknown"
    if max(width, height) <= 300:
        return "logo"
    if min(width, height) <= 150:
        return "logo"
    if min(width, height) > 0 and (max(width, height) / min(width, height)) >= 3.0:
        return "logo"
    if max(width, height) >= 500:
        return "photo"
    return "unknown"


def collect_images(model):
    """Every <img>/css image occurrence in the body, tiny or large.

    Metadata only here; bytes are added later when the pipeline downloads or
    archives the file. `cid:` images use the inline bytes when Gmail supplied them.
    """
    html = model.get("bodyHtml", "") or ""
    inline = model.get("inlineImages") or {}
    rows, seen = [], set()
    try:
        from msme.receive import placement
        pmap = placement.image_map(html)
    except Exception:
        placement, pmap = None, {}

    def add(src, source="html_img", width=0, height=0, alt="", title="", cid=""):
        src = _html.unescape((src or "").strip())
        if not src:
            return
        raw_src = src
        if src.startswith("data:"):
            src = src.split(",", 1)[0] + ",..."
        key = (raw_src, source)
        if key in seen:
            return
        seen.add(key)
        low = raw_src.lower()
        cid = cid or (raw_src[4:] if raw_src.lower().startswith("cid:") else "")
        data = (inline.get(cid) or b"") if cid else b""
        if data:
            try:
                from msme.receive import extract
                w, h = extract._image_dims(data)
                if w and h:
                    width, height = w, h
            except Exception:
                pass
        is_tracking = any(h in low for h in
                          ("/wf/open", "open?", "pixel", "beacon", "spacer", "1x1", "transparent"))
        is_signature = any(h in low for h in ("/mail-sig/", "signature")) or (
            width and height and (width <= 150 or height <= 60) and "logo" in low)
        kind = _image_kind("", raw_src, width, height, alt)
        usable = bool((kind == "photo") or
                      (kind == "logo" and max(width, height) >= config.BODY_LOGO_MIN_DIM))
        reason = ""
        if is_tracking:
            reason = "tracker"
        elif is_signature:
            reason = "signature"
        elif not (width and height):
            reason = "no_dimensions"
        row = {
            "name": cid or raw_src.split("?")[0].rstrip("/").split("/")[-1] or "image",
            "src": src[:1000],
            "source": source,
            "mime": _image_mime("", raw_src),
            "width": width, "height": height,
            "size": len(data) if data else 0,
            "sha1": hashlib.sha1(data).hexdigest() if data else "",
            "path": "",
            "kind": kind,
            "usable": usable,
            "chosen": False,
            "cid": cid,
            "reason": reason,
            "alt": (alt or "")[:300],
            "title": (title or "")[:300],
        }
        if pmap and placement:
            row.update(placement.fields(pmap.get(placement.norm_url(raw_src))))
        rows.append(row)

    # <img src/data-src/srcset>
    for tag in re.findall(r"<img\b[^>]*>", html, re.I):
        def attr(name):
            m = re.search(rf'{name}\s*=\s*["\']([^"\']+)["\']', tag, re.I)
            return _html.unescape(m.group(1)).strip() if m else ""
        src = attr("src") or attr("data-src")
        alt, title = attr("alt"), attr("title")
        try:
            w = int(attr("width") or 0)
            h = int(attr("height") or 0)
        except ValueError:
            w = h = 0
        if src:
            add(src, "html_img", w, h, alt, title)
        for candidate in re.split(r",\s*", attr("srcset")):
            u = candidate.strip().split(" ")[0]
            if u and not u.startswith(("data:", "cid:")):
                add(u, "html_img", 0, 0, alt, title)

    # CSS background-image
    for m in re.finditer(r"background-image\s*:\s*url\(([^)]+)\)", html, re.I):
        add(m.group(1).strip("'\""), "css_bg")

    return rows[:int(getattr(config, "MAX_ALL_IMAGES", 500) or 500)]


def build_email_model(service, msg_id, message=None):
    """Fetch + normalize one Gmail message into the email model dict.

    Example:
        m = normalize.build_email_model(gmail_service, "1a0ea6d2dad4b996")
        m["cleanBody"]   # cleaned body for the AI
        m["linksFound"]  # ["https://drive.google.com/...", ...]
    """
    if message is None:
        message = gmail.get_message(service, msg_id)
    payload = message["payload"]
    parsed = gmail.parse_message(payload)
    headers = parsed["headers"]

    subject = headers.get("subject", "")
    from_raw = headers.get("from", "")
    from_name = _display_name(from_raw)
    from_email = _extract_address(from_raw)
    date = headers.get("date", "")

    text = parsed["text"]
    if not text and parsed["html"]:
        text = _plain_text(parsed["html"])
    body_text = text

    thread_id = message.get("threadId", "")
    msg_id_str = message.get("id", "")

    # Attachment inventory (names + types + sizes — bytes are downloaded later)
    attachments = []
    cid_map = {}
    for att in parsed["attachments"]:
        rec = {
            "filename": att["filename"],
            "mimeType": att["mimeType"],
            "size": att.get("size", 0),
            "attachmentId": att.get("attachmentId", ""),
        }
        if att.get("contentId"):
            rec["contentId"] = att["contentId"]
            cid_map[att["contentId"]] = att["filename"]
        attachments.append(rec)

    # T-058: inline (cid:) image bytes when Gmail supplied them in the part body.
    inline_images = {}
    for part in parsed.get("inline") or []:
        cid = (part.get("cid") or "").strip()
        raw = part.get("data") or ""
        if not cid or not raw:
            continue
        try:
            inline_images[cid] = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
        except Exception:
            continue

    # Links found in the email body (used by the link-guard vs AI hallucination).
    # Visible text URLs + HTML href URLs (tag-stripping below drops href-only
    # links, which is how a branded press-kit button went missing).
    all_text = body_text + " " + re.sub(r"<[^>]+>", " ", parsed["html"])
    links = re.findall(r"https?://[^\s<>\"']+", all_text)
    links = [u.rstrip(".,;:)") for u in links if "malaysiasme.com.my" not in u]
    html_links = re.findall(r"""href=["'](https?://[^"']+)["']""", parsed["html"] or "")
    links += [_html.unescape(u).rstrip(".,;:)") for u in html_links if "malaysiasme.com.my" not in u]
    links_found = list(dict.fromkeys(links))
    # Anchor text helps the web probe tell "View the published release" from
    # a footer/social link. Keyed by the href; copied to resolved final URLs.
    link_texts = {}
    for m in re.finditer(r'<a\b[^>]*href=["\'](https?://[^"\']+)["\'][^>]*>(.*?)</a>',
                         parsed["html"] or "", re.I | re.S):
        href = _html.unescape(m.group(1)).strip()
        text = re.sub(r"<[^>]+>", " ", m.group(2))
        text = " ".join(_html.unescape(text).split())
        if href and text:
            link_texts[href] = (link_texts.get(href, "") + " " + text).strip()
    # Unwrap ESP click-trackers so hidden destinations (e.g. a Drive media-kit
    # folder behind a Mailjet redirect) are visible to link detection + the guard.
    for u in list(links_found):
        decoded = _decode_tracking_url(u)
        if decoded and decoded not in links_found:
            links_found.append(decoded)
            if u in link_texts and decoded not in link_texts:
                link_texts[decoded] = link_texts[u]
    # Reveal the destination of short/branded/tracker links by FOLLOWING the
    # redirect (e.g. go.mercedes-benz.com/2026AMGGT -> Google Drive folder).
    # Capped at 8 lookups per email to bound latency.
    resolved = 0
    link_resolutions = {}
    for u in list(links_found):
        if resolved >= 8:
            break
        if not u.startswith(("http://", "https://")) or "drive.google.com" in u:
            continue
        resolved += 1
        final = _resolve_redirect(u)
        if final and final != u:
            link_resolutions[u] = final
            if final not in links_found:
                links_found.append(final)
            if u in link_texts and final not in link_texts:
                link_texts[final] = link_texts[u]

    return {
        "from": f"{from_name} <{from_email}>" if from_name else (from_email or from_raw),
        "fromName": from_name,
        "fromEmail": from_email,
        "subject": subject,
        "threadId": thread_id,
        "messageId": msg_id_str,
        "rfc822MessageId": headers.get("message-id", "") or "",
        "date": date,
        "bodyText": body_text,
        "bodyHtml": parsed["html"],
        "cleanBody": _clean_body(body_text),
        "attachments": attachments,
        "linksFound": links_found,
        "linkTexts": link_texts,
        "linkResolutions": link_resolutions,
        "cidMap": cid_map,
        "inlineImages": inline_images,
        "bodyImageUrls": _image_urls(parsed["html"]),
        "rawEmail": (
            f"Subject: {subject}\nFrom: {from_raw}\nDate: {date}\n\n{body_text}"
        ),
        "cleanRawEmail": (
            f"Subject: {subject}\nFrom: {from_raw}\nDate: {date}\n\n{_clean_body(body_text)}"
        ),
    }

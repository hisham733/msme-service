# =============================================================================
# FILE HEADER
# file    : msme/receive/collect.py
# role    : Receive — source collection station (T-059)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : the "collect" step of one email, lifted out of pipeline._run_pipeline:
#           load attachments, pull embedded doc photos, Drive kit / Drive file /
#           Google Doc, Box, OneDrive, public web pages, body <img> and direct
#           asset links, then rank the article candidates. One Collection object
#           out; it never selects the article and never writes to the DB or the
#           archive.
# pages   : n/a (the pipeline feeds checklist.html)
# calls   : config, extract, gmail, normalize, drive_fetch, box_fetch,
#           onedrive_fetch, web_fetch
# called  : msme/receive/pipeline.py `_run_pipeline`
# amend   : stage names and their order are the trace contract; keep them.
#           `run()` writes its stage entries into the caller's `stages` dict and
#           calls `emit(stage, status, detail)` exactly where the pipeline did.
#           Tests: tests/test_pipeline_order.py, tests/test_collect_select.py.
# =============================================================================
"""Collection station: every source for one email, then the candidate pool.

Flow:
    attachments -> doc-embedded photos -> Drive kit / file / Google Doc
        -> Box -> OneDrive -> public web -> body images -> asset links
        -> rank candidates (D24 collect-then-select)

Example:
    c = collect.run(model, decision, service=None, stages=stages, emit=trace.append)
    c.ranked_candidates[0]["label"]   # -> "C1"
    c.needs_human                     # -> False
"""
import hashlib
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field

from msme import config
from msme.receive import (
    box_fetch,
    drive_fetch,
    extract,
    gmail,
    normalize,
    onedrive_fetch,
    web_fetch,
)


class MediaBudget:
    """Per-email byte/time budget (D56).

    "All images" is the goal, but one email must never block the single worker:
    once the budget is reached, further downloads are skipped and the trace records
    `reason='budget'`. Already-collected files are kept and indexed.
    """

    def __init__(self, max_bytes=0, max_seconds=0, started=None):
        self.max_bytes = int(max_bytes or 0)
        self.max_seconds = int(max_seconds or 0)
        self.bytes = 0
        self.started = started if started is not None else time.monotonic()
        self.stopped = ""

    def can_start(self):
        if self.stopped:
            return False
        if self.max_seconds and (time.monotonic() - self.started) >= self.max_seconds:
            self.stopped = "seconds"
            return False
        if self.max_bytes and self.bytes >= self.max_bytes:
            self.stopped = "bytes"
            return False
        return True

    def add(self, size):
        self.bytes += int(size or 0)
        if self.max_bytes and self.bytes >= self.max_bytes and not self.stopped:
            self.stopped = "bytes"

    def detail(self):
        return {"bytes": self.bytes, "maxBytes": self.max_bytes,
                "seconds": round(time.monotonic() - self.started, 1),
                "maxSeconds": self.max_seconds, "stopped": self.stopped}


def _trim_images_to_budget(images, budget):
    """Keep the largest-first list only while it fits the per-email byte budget."""
    out, total = [], 0
    for img in images or []:
        size = int(img.get("size") or 0)
        if budget.max_bytes and budget.bytes + total + size > budget.max_bytes:
            budget.stopped = "bytes"
            break
        out.append(img)
        total += size
    budget.add(total)
    return out


def image_ext(data):
    """File extension for image bytes (used to name collected assets)."""
    if data[:2] == b"\xff\xd8":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:2] == b"BM":
        return ".bmp"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return ".img"


def load_attachments(service, model, chosen_key=None, chosen_name=None):
    """Download every attachment; one failure must not abort the run.

    Returns ({filename: bytes}, [{"name", "error"}]). If the AI already picked a
    press-release file (`chosen_name`), we still load ALL attachments because
    any of them may hold text or media (D24: collect, then select).

    Example return:
        ({"Press Release - MRCA...docx": b"PK...", "logo.png": b"\x89PNG..."}, [])
    """
    files = {}
    failures = []
    for a in model["attachments"]:
        if not a.get("attachmentId"):
            continue
        name = a.get("filename") or "attachment"
        try:
            files[name] = gmail.download_attachment(
                service, model["messageId"], a["attachmentId"]
            )
        except Exception as e:
            failures.append({"name": name, "error": str(e)[:160]})
    return files, failures


def attachment_texts(files, chosen_name=""):
    """Extract text from EVERY PDF/DOCX attachment, chosen file first.

    D24: all document attachments are article candidates, not just the one the
    decide step picked. Long documents are capped by extract.expect later.
    """
    order = list(files.keys())
    if chosen_name:
        order.sort(key=lambda n: 0 if chosen_name.lower() in n.lower() else 1)
    out = []
    for name in order:
        if name.lower().endswith((".pdf", ".docx", ".doc")):
            try:
                text = extract.extract_text_from_bytes(files[name], name)
            except Exception:
                text = ""
            if text and text.strip():
                out.append({"name": name, "text": text})
    return out


def first_attachment_text(files, chosen_name=""):
    """Return the first non-empty attachment text (chosen file first).

    Kept as the legacy fallback; `attachment_texts` is the candidate source.
    """
    docs = attachment_texts(files, chosen_name)
    return docs[0]["text"] if docs else ""

def sha1_text(text):
    return hashlib.sha1((text or "")[:8000].encode("utf-8", "replace")).hexdigest()


def add_candidate(candidates, seen, source, name, text, url=""):
    """Add a fetched source to the article pool (dedupe by content)."""
    text = (text or "").strip()
    if len(text) < 120:
        return
    key = sha1_text(text)
    if key in seen:
        return
    seen.add(key)
    candidates.append({"source": source, "name": name or source, "url": url or "", "text": text})

RELEASE_RE = re.compile(
    r"for\s+immediate\s+release|news\s+provided\s+by|media\s+release|press\s+release|"
    r"siaran\s+akhbar|kenyataan\s+media|kuala\s+lumpur|petaling\s+jaya|putrajaya",
    re.I,
)
NOT_ARTICLE = re.compile(
    r"agenda|programme|program\b|schedule|itinerary|invitation|invite|report|summary|"
    r"fact\s*sheet|backgrounder|speech|ucapan|remarks|perasmian",
    re.I,
)

def candidate_score(subject, cand):
    """Deterministic pre-rank so the AI sees the most release-like sources first."""
    text = cand.get("text") or ""
    name = cand.get("name") or ""
    head = text[:2500]
    score = 0.0
    trust = {"attachment_pdf": 4, "attachment_docx": 4, "attachment_text": 3,
             "drive_link": 3, "onedrive_link": 3, "box_link": 3, "web_link": 2}
    score += trust.get(cand.get("source"), 1)
    if RELEASE_RE.search(head):
        score += 3
    if len(RELEASE_RE.findall(head)) >= 2:
        score += 1
    if NOT_ARTICLE.search(name):
        score -= 3
    if NOT_ARTICLE.search(head[:500]):
        score -= 1
    score += min(len(text) / 2000.0, 2.0)
    subj_tokens = key_tokens(norm_text(subject))
    if subj_tokens:
        head_tokens = key_tokens(norm_text(head))
        score += 4.0 * (len(subj_tokens & head_tokens) / len(subj_tokens))
    return score


def rank_candidates(subject, candidates, chosen_text=""):
    """Return the top-N candidates, always keeping the chosen attachment text."""
    ranked = sorted(candidates, key=lambda c: candidate_score(subject, c), reverse=True)
    top = ranked[:max(1, config.COLLECT_CANDIDATE_TOP_N)]
    if chosen_text:
        key = sha1_text(chosen_text)
        if not any(sha1_text(c["text"]) == key for c in top):
            chosen = next((c for c in ranked if sha1_text(c["text"]) == key), None)
            if chosen:
                top = top[: max(1, config.COLLECT_CANDIDATE_TOP_N - 1)] + [chosen]
    return top


def trusted_links_of(model, decision_link=""):
    """All links literally present in the email (dedupe), decision link guarded.

    The decide AI can hallucinate a URL; only follow it when normalize also saw
    it in the body. Short links were already resolved into `linksFound`.
    """
    links = list(model.get("linksFound", []) or [])
    if decision_link:
        a2 = re.sub(r"[#?].*$", "", decision_link).rstrip("/")
        for l in links:
            a1 = re.sub(r"[#?].*$", "", l).rstrip("/")
            if a1 == a2 or a1 in a2 or a2 in a1:
                links.insert(0, decision_link)
                break
    out = []
    for l in links:
        u = (l or "").strip()
        if not u.startswith(("http://", "https://")):
            continue
        if u not in out:
            out.append(u)
    return out

# Generic label + stop words dropped before subject/source similarity.
SUBJECT_STOP = set(
    "press statement release news media advisory update commentary op ed fwd re ref "
    "the and for from with this that a an on of to in by at as is are was were be been "
    "its it their we our you your "
    "dan untuk yang dengan ke di ini itu bagi serta akan pada oleh dari dalam adalah "
    "telah boleh tidak lebih sebagai baru tahun".split()
)


def norm_text(s):
    """Lowercase, strip Fwd/Re, turn punctuation into spaces, collapse."""
    s = re.sub(r"^(fwd|fw|re|ref)\s*:\s*", "", s or "", flags=re.I)
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def key_tokens(s):
    return {w for w in norm_text(s).split() if len(w) >= 3 and w not in SUBJECT_STOP}


def drive_block_reason(df):
    """Turn a refused Drive-file result into one editor-readable sentence."""
    owner = (df.get("owner") or "").strip()
    who = f" (owner: {owner})" if owner else ""
    reason = df.get("reason") or "unknown"
    if reason == "cannotDownloadFile":
        return (f"The Google Drive file{who} is view-only — its owner disabled download, "
                "so the PDF cannot be fetched. Ask the sender to enable download or re-share it.")
    if reason == "file_too_large":
        return f"The Google Drive file{who} is larger than the download cap, so it was not fetched."
    if reason == "unsupported_google_file":
        return "The Google Drive link points at a Google-native file that is not a document/PDF."
    if reason == "trashed":
        return "The Google Drive file is in the trash."
    if reason == "export_failed":
        return "The Google Doc could not be exported as text."
    if reason == "download_failed":
        return "The Google Drive file could not be downloaded (permission or network error)."
    if reason == "fetch_error":
        return f"The Google Drive file could not be checked: {df.get('error', '')}"
    return "The linked Google Drive file could not be used."


@dataclass
class Collection:
    """Everything the collection station found for one email.

    The pipeline reads these fields after `run()` and hands them to evidence,
    archive and the asset inventory. Nothing here is chosen yet: `candidates`
    is the pool, `ranked_candidates` is the pre-ranked shortlist for the AI.
    """

    files: dict = field(default_factory=dict)
    attachment_failures: list = field(default_factory=list)
    attachment_text: str = ""
    candidates: list = field(default_factory=list)
    ranked_candidates: list = field(default_factory=list)
    media_kit: dict | None = None
    media_kit_formatted: str | None = None
    media_source: str = "drive"
    drive_logo: bool = False
    drive_release_name: str = ""
    embed_images: dict = field(default_factory=dict)
    drive_file_pics: dict = field(default_factory=dict)
    drive_file_logos: dict = field(default_factory=dict)
    drive_file_image_src: dict = field(default_factory=dict)
    box_images: dict = field(default_factory=dict)
    box_originals: dict = field(default_factory=dict)
    onedrive_images: dict = field(default_factory=dict)
    onedrive_originals: dict = field(default_factory=dict)
    web_images: dict = field(default_factory=dict)
    web_logos: dict = field(default_factory=dict)
    web_image_src: dict = field(default_factory=dict)
    body_pics: dict = field(default_factory=dict)
    body_logos: dict = field(default_factory=dict)
    body_image_src: dict = field(default_factory=dict)
    body_place: dict = field(default_factory=dict)
    doc_all_images: dict = field(default_factory=dict)
    asset_pics: dict = field(default_factory=dict)
    asset_logos: dict = field(default_factory=dict)
    asset_image_src: dict = field(default_factory=dict)
    asset_extra: list = field(default_factory=list)
    needs_human: bool = False
    needs_human_reason: str = ""
    budget: object = field(default=None, repr=False)

    def inventory_kwargs(self, *, doc_images_detail=None, gallery_logos=None,
                         archive_dir=""):
        """The kwargs for pipeline._save_asset_inventory (T-058), in one place.

        Three paths save the inventory: normal finish, library update and
        ai_error. They used to repeat the same 14 arguments; they now share this.
        """
        return {
            "files": self.files,
            "media_kit": self.media_kit,
            "media_kit_source": self.media_source,
            "doc_images_detail": doc_images_detail,
            "body_pics": self.body_pics,
            "body_logos": self.body_logos,
            "body_place": self.body_place,
            "doc_all_images": self.doc_all_images,
            "asset_pics": self.asset_pics,
            "asset_logos": self.asset_logos,
            "drive_file_pics": self.drive_file_pics,
            "drive_file_logos": self.drive_file_logos,
            "onedrive_images": self.onedrive_images,
            "box_images": self.box_images,
            "web_images": self.web_images,
            "gallery_logos": gallery_logos or {},
            "src_maps": {"body": self.body_image_src, "asset": self.asset_image_src,
                         "drive_file": self.drive_file_image_src,
                         "web": self.web_image_src},
            "archive_dir": archive_dir,
            "extra_rows": self.asset_extra,
        }


def run(model, decision, *, service=None, stages=None, emit=None, web_allowed=True,
        web_mode="probe"):
    """Collect every source for one email and return a `Collection`.

    `stages` is the pipeline's stage dict (written exactly as before);
    `emit(stage, status, detail)` streams the same trace events. `web_allowed`
    is the pipeline's WEB_FETCH_MODE gate (off skips linked web pages and direct
    asset links; email body images are always collected — D53).
    """
    stages = stages if stages is not None else {}
    emit = emit or (lambda *a, **k: None)
    budget = MediaBudget(getattr(config, "MAX_MEDIA_BYTES_PER_EMAIL", 0),
                         getattr(config, "MAX_MEDIA_SECONDS_PER_EMAIL", 0))
    subject = model.get("subject", "")
    chosen_name = decision.get("chosenFileName", "") or ""
    files = {}
    attachment_failures = []
    attachment_text = ""
    candidates = []
    seen_candidates = set()
    ranked_candidates = []
    media_kit = None
    media_kit_formatted = None
    media_source = "drive"
    drive_logo = False
    drive_release_name = ""
    embed_images = {}
    doc_all_images = {}
    drive_file_pics = {}
    drive_file_logos = {}
    drive_file_image_src = {}
    box_images = {}
    box_originals = {}
    onedrive_images = {}
    onedrive_originals = {}
    web_images = {}
    web_logos = {}
    web_image_src = {}
    body_pics = {}
    body_logos = {}
    body_image_src = {}
    body_place = {}
    asset_pics = {}
    asset_logos = {}
    asset_image_src = {}
    asset_extra = []
    needs_human = False
    needs_human_reason = ""

    # 2) Load attachments and extract text from the chosen PDF/DOCX.
    files, attachment_failures = load_attachments(service, model, chosen_name=chosen_name)
    attachment_text = first_attachment_text(files, chosen_name)
    # D24 collect-then-select: every fetched text becomes an article candidate.
    candidates = []
    seen_candidates = set()
    _chosen_docs = attachment_texts(files, chosen_name)
    for d in _chosen_docs:
        _src = "attachment_pdf" if d["name"].lower().endswith(".pdf") else "attachment_docx"
        add_candidate(candidates, seen_candidates, _src, d["name"], d["text"])
    stages["load_attachments"] = {
        "status": "done",
        "detail": {
            "attachmentCount": len(files),
            "attachments": [{"name": n, "size": len(d)} for n, d in files.items()],
            "attachmentTextLen": len(attachment_text),
            "texts": [{"name": d["name"], "textLen": len(d["text"])} for d in _chosen_docs],
            "failures": attachment_failures,
        },
    }
    emit("load_attachments", "done", stages["load_attachments"]["detail"])

    # 2a) Pull embedded PHOTOS out of EVERY article DOCX/PDF (not only the one
    # the decide step picked). Names are prefixed per file so two docs cannot
    # overwrite each other; identical bytes are de-duplicated.
    embed_images = {}
    doc_all_images = {}
    try:
        _seen_embed = set()
        for fn, b in files.items():
            if not fn.lower().endswith((".docx", ".doc", ".pdf")):
                continue
            try:
                # D56: store every image in the document, not only the photos.
                imgs = extract.extract_doc_images(b, fn, only_photos=False)
            except Exception as e:
                print(f"[pipeline] embedded image extract failed for {fn}: {e}")
                continue
            stem = re.sub(r"[^\w-]", "_", os.path.splitext(os.path.basename(fn))[0])[:24]
            for k, v in imgs.items():
                h = hashlib.sha1(v).hexdigest()
                if h in _seen_embed:
                    continue
                _seen_embed.add(h)
                name = f"{stem}-{k}"
                doc_all_images[name] = v
                if extract._kind_from_bytes(v) == "photo":
                    embed_images[name] = v
    except Exception as e:
        print(f"[pipeline] embedded image extract failed: {e}")

    # 2b) Drive media kit. Fetch it whenever ANY Google Drive folder link is
    # present in the email — even when an attachment article exists — so the
    # richer Drive media (higher-res photos, other-language PDFs) is merged too.
    # link-guard: only links literally present in the email (or revealed by
    # redirect resolution in normalize) count, which kills hallucinated links.
    media_kit = None
    media_kit_formatted = None
    media_source = "drive"
    drive_logo = False
    # Link-guard: a decide link is trusted only when normalize also saw it.
    _decision_link = decision.get("linkToFetch", "") or ""
    trusted_links = trusted_links_of(model, _decision_link)
    media_link = _decision_link if (_decision_link and _decision_link in trusted_links) else ""

    drive_link = ""
    drive_release_name = ""
    # (a) prefer the decider's link when it is itself a Drive folder link
    if "drive.google.com" in media_link and "/folders/" in media_link:
        drive_link = media_link
    # (b) otherwise trust any Drive folder link found in the email
    if not drive_link:
        for l in trusted_links:
            if "drive.google.com" in l and "/folders/" in l:
                drive_link = l
                break
    # (c) a short/branded media-kit link (bit.ly/…) may itself resolve to Drive/OneDrive.
    if media_link and not drive_link:
        low = media_link.lower()
        if ("drive.google.com" not in low and "onedrive.live.com" not in low
                and "1drv.ms" not in low and not box_fetch.is_box_link(media_link)):
            final = normalize._resolve_redirect(media_link)
            if final:
                if "drive.google.com" in final:
                    if "/folders/" in final:
                        drive_link = final
                    else:
                        media_link = final
                elif "1drv.ms" in final or "onedrive.live.com" in final:
                    media_link = final
    if drive_link:
        fm = re.search(r"/folders/([A-Za-z0-9_-]+)", drive_link)
        folder_id = fm.group(1) if fm else None
        if folder_id:
            media_kit = drive_fetch.fetch_media_kit(folder_id)
            media_kit["images"] = _trim_images_to_budget(media_kit.get("images") or [], budget)
            media_kit_formatted = drive_fetch.format_media_kit(media_kit)
            drive_logo = media_kit.get("docHasEmbeddedImage", False)
            # position-aware classification of the media-kit docs
            drive_doc_logo = media_kit.get("docLogos", False)
            drive_doc_photo = media_kit.get("docPhotos", False)
            # Prefer the release-named doc (multilingual), never the longest
            # speech/deck. The picker is shared with format_media_kit.
            release_doc = drive_fetch.pick_release_doc(media_kit)
            if release_doc and (release_doc.get("text") or "").strip():
                drive_release_name = release_doc.get("name", "")
                if not attachment_text:
                    attachment_text = release_doc["text"]
            # D24: every doc in the kit is a candidate, not only the picked one.
            for d in media_kit.get("mediaKit", []):
                add_candidate(candidates, seen_candidates, "drive_link",
                               d.get("name", ""), d.get("text", ""), drive_link)
            stages["drive_fetch"] = {
                "status": "done",
                "detail": {
                    "folderId": folder_id,
                    "docs": [{"name": d["name"], "textLen": len(d["text"])} for d in media_kit.get("mediaKit", [])],
                    "images": len(media_kit.get("images", [])),
                    "imagesTruncated": media_kit.get("imagesTruncated", False),
                    "docHasEmbeddedImage": drive_logo,
                    "docLogos": drive_doc_logo,
                    "docPhotos": drive_doc_photo,
                    "selected": drive_release_name,
                    "docImageDetails": media_kit.get("docImageDetails", []),
                },
            }
        else:
            stages["drive_fetch"] = {"status": "done", "detail": {"folderId": None, "note": "no folder id in link"}}

    # 2b-2) Drive FILE link — one PDF/DOCX (e.g. /file/d/<id>/view), not a
    # media-kit folder. Some senders link a single 30+ MB PDF instead of attaching
    # it. A refused download (owner disabled download) is a deliberate outcome:
    # record it and mark the run needs_human — never archive the cover note.
    needs_human = False
    needs_human_reason = ""
    drive_file_pics = {}
    drive_file_logos = {}
    drive_file_image_src = {}
    # 2b-1) Google Doc link (docs.google.com/document/d/<id>) — a Drive-native
    # document, not a Drive file link. Export its text (D23).
    doc_ids = []
    if not drive_link:
        for l in ([media_link] if media_link else []) + trusted_links:
            _d = drive_fetch.doc_id_from_link(l)
            if _d and _d not in doc_ids:
                doc_ids.append(_d)
            if len(doc_ids) >= 2:
                break
    doc_id = doc_ids[0] if doc_ids else ""
    if doc_id and not drive_link:
        try:
            df = drive_fetch.fetch_file(doc_id)
            if df.get("ok"):
                drive_release_name = df.get("name") or drive_release_name
                add_candidate(candidates, seen_candidates, "drive_link",
                               df.get("name", "Google Doc"), df.get("text") or "",
                               f"https://docs.google.com/document/d/{doc_id}")
                if not attachment_text:
                    attachment_text = df.get("text") or ""
                stages["google_doc_fetch"] = {
                    "status": "done",
                    "detail": {"docId": doc_id, "name": df.get("name", ""),
                               "mimeType": df.get("mimeType", ""),
                               "textLen": len(df.get("text") or ""),
                               "extraDocIds": doc_ids[1:]},
                }
                if not attachment_text.strip():
                    needs_human = True
                    needs_human_reason = "The linked Google Doc was exported but contained no text."
            else:
                stages["google_doc_fetch"] = {
                    "status": "blocked",
                    "detail": {"docId": doc_id, "reason": df.get("reason", ""),
                               "error": df.get("error", "")},
                }
                if not attachment_text:
                    needs_human = True
                    needs_human_reason = drive_block_reason(df)
        except Exception as e:
            stages["google_doc_fetch"] = {"status": "error", "detail": {"error": str(e)[:160]}}
            if not attachment_text:
                needs_human = True
                needs_human_reason = f"Google Doc fetch failed: {str(e)[:140]}"
    file_link = ""
    if not drive_link:
        if drive_fetch.file_id_from_link(media_link):
            file_link = media_link
        if not file_link:
            for l in trusted_links:
                if drive_fetch.file_id_from_link(l):
                    file_link = l
                    break
    if file_link and not drive_link:
        file_id = drive_fetch.file_id_from_link(file_link)
        try:
            df = drive_fetch.fetch_file(file_id)
        except Exception as e:
            df = {"ok": False, "reason": "fetch_error", "error": str(e),
                  "name": "", "size": 0, "owner": ""}
        if df.get("ok"):
            fname = df.get("name") or "drive-file"
            raw = df.get("bytes", b"")
            budget.add(len(raw))
            files[fname] = raw
            drive_release_name = fname
            mime = (df.get("mimeType") or "").lower()
            is_image = (mime.startswith("image/")
                        or fname.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")))
            fetched_text = ""
            kind = ""
            if is_image:
                # A linked IMAGE is media, not the article source: keep the body
                # article and count the image (photo or logo). Never needs_human.
                w, h = extract._image_dims(raw)
                kind = ("logo" if "logo" in fname.lower()
                        else extract._kind_from_bytes(raw))
                if kind == "photo":
                    drive_file_pics[fname] = raw
                    drive_file_image_src[fname] = f"drive:{file_id}"
                elif kind == "logo" and max(w, h) >= config.BODY_LOGO_MIN_DIM:
                    drive_file_logos[fname] = raw
                    drive_file_image_src[fname] = f"drive:{file_id}"
            else:
                fetched_text = (df.get("text") or "")
                _src = "attachment_pdf" if fname.lower().endswith(".pdf") else "drive_link"
                add_candidate(candidates, seen_candidates, _src, fname, fetched_text, file_link)
                if not attachment_text:
                    attachment_text = fetched_text
            stages["drive_file_fetch"] = {
                "status": "done",
                "detail": {
                    "fileId": file_id,
                    "name": fname,
                    "mimeType": mime,
                    "kind": kind or "document",
                    "size": df.get("size", 0),
                    "owner": df.get("owner", ""),
                    "textLen": len(fetched_text),
                    "canDownload": df.get("canDownload", True),
                },
            }
            if not is_image and not attachment_text.strip():
                needs_human = True
                needs_human_reason = ("The Google Drive file was downloaded but no text could be "
                                      "extracted (likely a scanned/image-only PDF).")
        elif df.get("reason") == "is_folder":
            # A /file/d/<id> link can point at a FOLDER (MATRADE). Treat it as a
            # media kit, not a failed file.
            folder_id = df.get("folderId") or file_id
            try:
                media_kit = drive_fetch.fetch_media_kit(folder_id)
                media_kit["images"] = _trim_images_to_budget(media_kit.get("images") or [], budget)
                media_kit_formatted = drive_fetch.format_media_kit(media_kit)
                media_source = "drive"
                drive_logo = media_kit.get("docHasEmbeddedImage", False)
                release_doc = drive_fetch.pick_release_doc(media_kit)
                if release_doc and (release_doc.get("text") or "").strip():
                    drive_release_name = release_doc.get("name", "")
                    if not attachment_text:
                        attachment_text = release_doc["text"]
                for d in media_kit.get("mediaKit", []):
                    add_candidate(candidates, seen_candidates, "drive_link",
                                   d.get("name", ""), d.get("text", ""), file_link)
                stages["drive_fetch"] = {
                    "status": "done",
                    "detail": {
                        "folderId": folder_id,
                        "docs": [{"name": d["name"], "textLen": len(d["text"])}
                                 for d in media_kit.get("mediaKit", [])],
                        "images": len(media_kit.get("images", [])),
                        "docLogos": media_kit.get("docLogos", False),
                        "docPhotos": media_kit.get("docPhotos", False),
                        "selected": drive_release_name,
                        "docImageDetails": media_kit.get("docImageDetails", []),
                    },
                }
                if not (media_kit.get("mediaKit") or media_kit.get("images")
                        or media_kit.get("originals")):
                    needs_human = True
                    needs_human_reason = "The Google Drive folder is empty (no documents or images)."
            except Exception as e:
                needs_human = True
                needs_human_reason = f"Google Drive folder fetch failed: {str(e)[:140]}"
                stages["drive_fetch"] = {"status": "error", "detail": {"error": str(e)[:160]}}
        else:
            needs_human_reason = drive_block_reason(df)
            stages["drive_file_fetch"] = {
                "status": "blocked",
                "detail": {
                    "fileId": file_id,
                    "name": df.get("name", ""),
                    "mimeType": df.get("mimeType", ""),
                    "size": df.get("size", 0),
                    "owner": df.get("owner", ""),
                    "canDownload": df.get("canDownload", False),
                    "reason": df.get("reason", ""),
                    "error": df.get("error", ""),
                },
            }
            if not attachment_text:
                needs_human = True

    # 2c) Fix B — Box.com press kit. If the email (or decider) points at a PUBLIC
    # Box shared folder, fetch its photos/docs directly (no login).
    box_images = {}
    box_originals = {}
    box_images_all = []
    box_link = ""
    if media_link and box_fetch.is_box_link(media_link):
        box_link = media_link
    if not box_link:
        for l in trusted_links:
            if box_fetch.is_box_link(l):
                box_link = l
                break
    if box_link:
        try:
            box_kit = box_fetch.fetch_press_kit(box_link)
            budget.add(sum(len(im.get("bytes") or b"") for im in box_kit.get("images", [])))
            box_images_all = box_kit.get("imagesAll") or []
            for im in box_kit.get("images", []):
                box_images[im["name"]] = im["bytes"]
            for o in box_kit.get("originals", []):
                box_originals[o["name"]] = o["bytes"]
            docs = sorted(box_kit.get("docs", []), key=lambda d: len(d.get("text", "")), reverse=True)
            for d in docs:
                add_candidate(candidates, seen_candidates, "box_link",
                               d.get("name", ""), d.get("text", ""), box_link)
            if not attachment_text and docs and docs[0].get("text"):
                attachment_text = docs[0]["text"]
            stages["box_fetch"] = {"status": "done", "detail": box_kit.get("detail", {})}
        except Exception as e:
            stages["box_fetch"] = {"status": "error", "detail": {"error": str(e)[:150]}}

    # 2c-2) OneDrive public share (1drv.ms / onedrive.live.com) — folder or file.
    # Same kit shape as Drive; guest cookie + v2.0 item API (D15).
    onedrive_images = {}
    onedrive_originals = {}
    onedrive_images_all = []
    onedrive_link = ""
    for l in trusted_links:
        if onedrive_fetch.is_onedrive_link(l):
            onedrive_link = l
            break
    if onedrive_link:
        try:
            od = onedrive_fetch.fetch_kit(onedrive_link)
            budget.add(sum(len(i.get("bytes") or b"") for i in od.get("images", [])))
            onedrive_images_all = od.get("imagesAll") or []
            if od.get("mediaKit") or od.get("images") or od.get("originals"):
                if not media_kit:
                    media_kit = od
                    media_source = "onedrive"
                    media_kit_formatted = drive_fetch.format_media_kit(od)
                drive_logo = drive_logo or od.get("docHasEmbeddedImage", False)
                release_doc = drive_fetch.pick_release_doc(od)
                if release_doc and (release_doc.get("text") or "").strip():
                    drive_release_name = drive_release_name or release_doc.get("name", "")
                    if not attachment_text:
                        attachment_text = release_doc["text"]
                for d in od.get("mediaKit", []):
                    add_candidate(candidates, seen_candidates, "onedrive_link",
                                   d.get("name", ""), d.get("text", ""), onedrive_link)
                onedrive_images = {i["name"]: i["bytes"] for i in od.get("images", []) if i.get("bytes")}
                onedrive_originals = {d["name"]: d["bytes"] for d in od.get("originals", []) if d.get("bytes")}
            stages["onedrive_fetch"] = {"status": "done", "detail": od.get("detail", {})}
        except Exception as e:
            stages["onedrive_fetch"] = {"status": "error", "detail": {"error": str(e)[:160]}}

    # 2c-3) Public web article/speech links. D24: follow them even when the
    # email already has an attachment/Drive article, because the page may hold
    # the full-size photo or a more complete release. Text is a candidate; the
    # extract AI decides which source is the article.
    web_images = {}
    web_logos = {}
    web_image_src = {}
    web_images_all = []
    web_attempts = []
    web_articles = []
    web_publisher_logos = []
    web_urls = (web_fetch.candidate_links(trusted_links, model.get("linkTexts") or {},
                                          mode=web_mode)
                if web_allowed else [])
    for web_url in web_urls:
        if not budget.can_start():
            break
        wf = web_fetch.fetch_article(web_url)
        if wf.get("ok") and wf.get("is_article"):
            _title = (wf.get("title") or "").strip()
            _text = wf["text"]
            if _title and _title.lower() not in _text[:200].lower():
                _text = _title + "\n\n" + _text
            add_candidate(candidates, seen_candidates, "web_link",
                           _title or web_url, _text, web_url)
            drive_release_name = drive_release_name or _title
            if not attachment_text:
                attachment_text = _text
            budget.add(sum(len(i.get("bytes") or b"") for i in wf.get("images", [])))
            web_images.update({i["name"]: i["bytes"] for i in wf.get("images", [])})
            for _i in wf.get("images", []):
                web_image_src[_i["name"]] = _i.get("url", "")
            web_images_all += wf.get("imagesAll") or []
            # All site brand logos are publisher_logos, never hasLogo.
            web_publisher_logos += wf.get("publisher_logos", [])
            web_articles.append({"url": web_url, "title": _title[:120],
                                 "textLen": len(_text),
                                 "images": len(wf.get("images", []))})
            web_attempts.append({"url": web_url, "result": "article",
                                 "textLen": len(_text),
                                 "images": len(wf.get("images", []))})
        else:
            web_attempts.append({"url": web_url, "result": "not article",
                                 "reason": wf.get("reason", "")})
    if web_mode == "off":
        stages["web_fetch"] = {"status": "skipped",
                               "detail": {"reason": "WEB_FETCH_MODE=off", "mode": web_mode}}
    elif web_urls:
        stages["web_fetch"] = {
            "status": "done" if (web_articles or web_images) else "empty",
            "detail": {"mode": web_mode, "tried": len(web_urls),
                       "articles": web_articles[:6], "attempts": web_attempts[:6],
                       "images": list(web_images),
                       "publisherLogos": web_publisher_logos[:10]},
        }

    # 2d) Images embedded in the HTML body (<img src="https://...">). Many
    # senders inline press photos/logos instead of attaching them. Web-sized
    # photos are 30-100 KB, so the 1 MB attachment rule does NOT apply:
    #   - photo dimensions  -> body_pics  (hasPic)
    #   - logo >= 200 px    -> body_logos (hasLogo); icons/signature <= 200 skipped
    # D53: body images are part of the email, so WEB_FETCH_MODE=off never drops
    # them. The mode gates linked web pages and direct asset links only.
    body_pics = {}
    body_logos = {}
    body_image_src = {}
    body_image_skips = []
    body_urls = list(model.get("bodyImageUrls", []) or [])

    for idx, url in enumerate(body_urls, 1):
        if not budget.can_start():
            body_image_skips.append({"url": url, "reason": "budget"})
            break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=config.BODY_IMAGE_TIMEOUT) as resp:
                data = resp.read(config.BODY_IMAGE_MAX_BYTES + 1)
            budget.add(len(data))
            if len(data) > config.BODY_IMAGE_MAX_BYTES:
                body_image_skips.append({"url": url, "reason": "too_large"})
                continue
            if len(data) < config.BODY_IMAGE_MIN_BYTES:
                body_image_skips.append({"url": url, "reason": "empty_or_error"})
                continue
            # D24: dimensions decide, never the file size. An 8.6 KB 250x87
            # logo is media; a 1x1 tracker still fails the 200 px logo floor.
            w, h = extract._image_dims(data)
            if w <= 0 or h <= 0:
                body_image_skips.append({"url": url, "reason": "unreadable_dimensions"})
                continue
            kind = extract._kind_from_bytes(data)
            if kind == "photo":
                name = f"bodyphoto-{idx}{image_ext(data)}"
                body_pics[name] = data
                body_image_src[name] = url
            elif kind == "logo" and max(w, h) >= config.BODY_LOGO_MIN_DIM:
                name = f"bodylogo-{idx}{image_ext(data)}"
                body_logos[name] = data
                body_image_src[name] = url
            else:
                body_image_skips.append({"url": url, "reason": f"kind={kind}",
                                         "dims": [w, h]})
        except Exception as e:
            body_image_skips.append({"url": url, "reason": str(e)[:100]})
    if body_urls:
        stages["body_images"] = {
            "status": "done" if (body_pics or body_logos) else "empty",
            "detail": {
                "found": len(body_urls),
                "photos": list(body_pics),
                "logos": list(body_logos),
                "skipped": body_image_skips[:8],
            },
        }

    # 2d-1) D56: inline cid: images are part of the email; store them too.
    # Tiny icons/signature images stay out (junk-out rule).
    try:
        _cimgs = {r.get("cid"): r for r in normalize.collect_images(model)
                  if r.get("cid")}
    except Exception:
        _cimgs = {}
    for _cid, _data in (model.get("inlineImages") or {}).items():
        if not _data:
            continue
        meta = _cimgs.get(_cid) or {}
        if meta.get("is_signature") or meta.get("is_tracking"):
            continue
        w, h = extract._image_dims(_data)
        if w <= 0 or h <= 0 or max(w, h) < config.BODY_LOGO_MIN_DIM:
            continue
        safe = re.sub(r"[^A-Za-z0-9_-]", "_", str(_cid))[:40]
        name = f"inline-{safe}{image_ext(_data)}"
        if extract._kind_from_bytes(_data) == "photo":
            body_pics[name] = _data
        else:
            body_logos[name] = _data
        body_image_src[name] = "cid:" + str(_cid)
        budget.add(len(_data))

    # 2d-2) D53: structural placement for each collected body image. Stored in
    # email_image so the database knows where in the email the image sits.
    body_place = {}
    try:
        from msme.receive import placement
        _pmap = placement.image_map(model.get("bodyHtml", "") or "")
        for _n in list(body_pics) + list(body_logos):
            _url = body_image_src.get(_n) or ""
            body_place[_n] = placement.fields(_pmap.get(placement.norm_url(_url)))
    except Exception as e:  # noqa: BLE001 — placement must not fail the run
        print(f"[pipeline] body placement failed: {e}")

    # 2e) Direct asset links ("Click to download" PNG/logo). Only a response that
    # IS an image is accepted; an HTML page is not parsed (T-013). A filename/URL
    # containing "logo" wins over dimensions (a 1220x1281 logo is not a photo).
    asset_pics = {}
    asset_logos = {}
    asset_image_src = {}
    asset_attempts = []
    asset_candidates = []
    _asset_hints = ("/download/", "press-kit", "presskit", "media-kit", "mediakit",
                    "media_outreach", "/asset", ".png", ".jpg", ".jpeg", ".gif")

    def _add_asset(u):
        u = (u or "").strip()
        if not u.startswith(("http://", "https://")):
            return
        low = u.lower()
        if any(h in low for h in ("facebook.com", "twitter.com", "linkedin.com",
                                  "instagram.com", "sendgrid.net", "/wf/open")):
            return
        if "drive.google.com" in low or box_fetch.is_box_link(u):
            return
        if u not in asset_candidates:
            asset_candidates.append(u)

    for u in (([media_link] + list(model.get("linksFound", []))) if web_allowed else []):
        if any(h in (u or "").lower() for h in _asset_hints):
            _add_asset(u)
    for url in asset_candidates[:config.ASSET_LINK_MAX_LINKS]:
        if not budget.can_start():
            break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=config.ASSET_LINK_TIMEOUT) as resp:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                disp = resp.headers.get("Content-Disposition") or ""
                data = resp.read(config.ASSET_LINK_MAX_BYTES + 1)
            budget.add(len(data))
            if "image/" not in ctype:
                asset_attempts.append({"url": url, "result": f"not an image ({ctype[:40]})"})
                continue
            if len(data) > config.ASSET_LINK_MAX_BYTES:
                asset_attempts.append({"url": url, "result": "too_large"})
                continue
            m = re.search(r'filename="?([^";]+)', disp, re.I)
            fname = os.path.basename(m.group(1).strip()) if m else os.path.basename(url.split("?")[0])
            w, h = extract._image_dims(data)
            hint = (fname + " " + url).lower()
            kind = "logo" if "logo" in hint else extract._kind_from_bytes(data)
            ext = image_ext(data)
            n = len(asset_pics) + len(asset_logos) + 1
            if kind == "logo" and max(w, h) >= config.BODY_LOGO_MIN_DIM:
                name = f"assetlogo-{n}{ext}"
                asset_logos[name] = data
                asset_image_src[name] = url
                asset_attempts.append({"url": url, "result": f"logo {w}x{h}", "name": name})
            elif kind == "photo":
                name = f"assetphoto-{n}{ext}"
                asset_pics[name] = data
                asset_image_src[name] = url
                asset_attempts.append({"url": url, "result": f"photo {w}x{h}", "name": name})
            else:
                asset_attempts.append({"url": url, "result": f"kind={kind}", "dims": [w, h]})
        except Exception as e:
            asset_attempts.append({"url": url, "result": str(e)[:100]})
    if not web_allowed:
        stages["asset_link"] = {"status": "skipped",
                                "detail": {"reason": "WEB_FETCH_MODE=off"}}
    elif asset_candidates:
        stages["asset_link"] = {
            "status": "done" if (asset_pics or asset_logos) else "empty",
            "detail": {"tried": len(asset_candidates[:config.ASSET_LINK_MAX_LINKS]),
                       "photos": list(asset_pics), "logos": list(asset_logos),
                       "attempts": asset_attempts[:4]},
        }

    # T-058: metadata rows for images a kit/web page reported but did not download.
    _asset_extra = []
    try:
        from msme.receive import asset_collect as _ac
        _asset_extra = (_ac.rows_from_kit({"imagesAll": web_images_all}, "web")
                        + _ac.rows_from_kit({"imagesAll": onedrive_images_all}, "onedrive")
                        + _ac.rows_from_kit({"imagesAll": box_images_all}, "box"))
    except Exception as e:  # noqa: BLE001
        print(f"[pipeline] asset extra rows failed: {e}")

    # 3) Collect -> select. The AI sees the email body plus the best fetched
    #    candidates (attachments, Drive, OneDrive, Box, web) and chooses the
    #    actual article. Nothing is chosen by source priority before this point.
    _fetch_keys = ("drive_fetch", "drive_file_fetch", "google_doc_fetch", "box_fetch",
                   "onedrive_fetch", "web_fetch", "body_images", "asset_link")
    _fetch_detail = {k: stages[k]["detail"] for k in _fetch_keys if k in stages}
    if _fetch_detail:
        emit("fetch", "done", _fetch_detail)
    ranked_candidates = rank_candidates(subject, candidates, attachment_text)
    for i, c in enumerate(ranked_candidates, 1):
        c["label"] = f"C{i}"
    stages["collect"] = {
        "status": "done",
        "detail": {
            "candidates": len(candidates),
            "selectedForAI": [
                {"label": c["label"], "source": c["source"], "name": c["name"],
                 "textLen": len(c["text"]), "score": round(candidate_score(subject, c), 2)}
                for c in ranked_candidates
            ],
            "dropped": max(0, len(candidates) - len(ranked_candidates)),
            "mediaBudget": budget.detail(),
        },
    }
    emit("collect", "done", stages["collect"]["detail"])

    return Collection(
        files=files,
        attachment_failures=attachment_failures,
        attachment_text=attachment_text,
        candidates=candidates,
        ranked_candidates=ranked_candidates,
        media_kit=media_kit,
        media_kit_formatted=media_kit_formatted,
        media_source=media_source,
        drive_logo=drive_logo,
        drive_release_name=drive_release_name,
        embed_images=embed_images,
        drive_file_pics=drive_file_pics,
        drive_file_logos=drive_file_logos,
        drive_file_image_src=drive_file_image_src,
        box_images=box_images,
        box_originals=box_originals,
        onedrive_images=onedrive_images,
        onedrive_originals=onedrive_originals,
        web_images=web_images,
        web_logos=web_logos,
        web_image_src=web_image_src,
        body_pics=body_pics,
        body_logos=body_logos,
        body_image_src=body_image_src,
        body_place=body_place,
        doc_all_images=doc_all_images,
        asset_pics=asset_pics,
        asset_logos=asset_logos,
        asset_image_src=asset_image_src,
        asset_extra=asset_extra,
        needs_human=needs_human,
        needs_human_reason=needs_human_reason,
        budget=budget,
    )

# =============================================================================
# FILE HEADER
# file    : msme/receive/archive.py
# role    : Receive — local article archive
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : create emails/<Subject>/ with the article .md, images/ and originals/.
# pages   : n/a (the filter pages read the result)
# calls   : config.LOCAL_ARCHIVE_DIR, os/re
# called  : pipeline.py (lazy import)
# amend   : folder and file naming are looked up by filter_service archive routes — never change silently.
#           Test: run one email and confirm the folder appears under emails/
# =============================================================================
"""Archive: save article + images + originals to the LOCAL PC filesystem.

A folder is created per email under config.LOCAL_ARCHIVE_DIR, named after the
subject. Inside: article.md, images/, and originals/ (original PDF/DOCX).
No Google Drive upload.

Example on-disk layout:
    emails/MALAYSIAS-EXPORTS-RISE-31.4-PERCENT/
        MALAYSIAS-EXPORTS-RISE-31.4-PERCENT.md   <- the article
        images/hero.jpg
        originals/EN_RELEASE.docx
"""
import hashlib
import mimetypes
import os
import re
from pathlib import Path

from msme import config


def _sanitize(name):
    """Make a filesystem-safe name (keep letters/numbers/space/dash/dot)."""
    s = re.sub(r"[^\w\s.-]", "", name or "").strip()
    s = re.sub(r"\s+", " ", s).strip()
    s = s[:90]
    return s or "article"


def _clean_subject(subject):
    """Folder name = subject minus Fwd/Re/[PRESS RELEASE] prefixes.

    Example:
        _clean_subject("Fwd: [PRESS RELEASE] Company Launches Product")
        -> "Company Launches Product"
    """
    s = re.sub(r"^(fwd|fw|re|ref):\s*", "", subject or "", flags=re.IGNORECASE).strip()
    s = re.sub(r"^[\[\(\s]*(for immediate release|press release|news release|media release)[\]:\)\s]*",
               "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^\[[^\]]*\]\s*", "", s).strip()
    return _sanitize(s)


def _ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def _safe_name(name):
    """Filesystem-safe filename with a hard length cap (avoids Errno 36)."""
    base = os.path.basename(name or "file")
    stem, ext = os.path.splitext(base)
    stem = re.sub(r"[^\w\s.-]", "", stem).strip() or "file"
    stem = re.sub(r"\s+", " ", stem).strip()
    if len(stem) > 100:
        stem = stem[:100]
    if len(ext) > 10:
        ext = ext[:10]
    return stem + ext


def archive_email(model, article_text, article_name, email_images, email_originals=None,
                  drive_images=None, drive_originals=None, drive=None, run_id=None,
                  budget=None, origin_sources=None):
    """Save article + images + originals to the local PC filesystem.

    Args:
        model:          the normalized email model (subject/date used for naming)
        article_text:   the article markdown/text to save as article.md
        article_name:   base name for the article file (e.g. "Company-Launches")
        email_images:   dict {filename: bytes} (email attachments)
        email_originals: dict {filename: bytes} (extra originals, e.g. Box docs)
        drive_images:   list of {name, id} to download from Drive into images/
        drive_originals: list of {name, id} to download from Drive into originals/
        drive:          Drive service needed to download drive_images/originals

    Returns:
        (folder_path, uploaded_info) where uploaded_info = {
            "article": "X.md", "images": n, "originals": n, "files": [...], "path": ...}
    """
    subject = model.get("subject", "")
    date = (model.get("date", "") or "")[:10]
    folder_name = _clean_subject(subject) or "article"

    root = config.LOCAL_ARCHIVE_DIR
    _ensure_dir(root)

    # avoid clobbering: if folder exists, append a numeric suffix
    folder_path = os.path.join(root, folder_name)
    n = 1
    while os.path.exists(folder_path):
        folder_path = os.path.join(root, f"{folder_name}_{n}")
        n += 1
    _ensure_dir(folder_path)
    _ensure_dir(os.path.join(folder_path, "images"))
    _ensure_dir(os.path.join(folder_path, "originals"))

    uploaded = {"article": None, "images": 0, "originals": 0, "files": [],
                "path": folder_path, "saved": {}, "doc_images": [],
                "drive_saved": [], "originals_saved": []}
    sha1_to_path = {}

    # article .md (markdown file with the verbatim release text)
    if article_text and article_name:
        file_name = _sanitize(article_name) + ".md"
        with open(os.path.join(folder_path, file_name), "w", encoding="utf-8") as f:
            f.write(article_text)
        uploaded["article"] = file_name
        uploaded["files"].append(file_name)

    def _file_kind(name):
        ext = os.path.splitext(name or "")[1].lower().lstrip(".")
        return ext or "other"

    def _file_mime(name):
        ext = _file_kind(name)
        known = {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "doc": "application/msword",
            "txt": "text/plain",
            "md": "text/markdown",
        }
        return known.get(ext) or mimetypes.guess_type(name)[0] or ""

    def _save(name, data, sub, source=""):
        """Write bytes to folder_path/[sub/]name; one file per sha1 in images/.

        Returns the absolute path. A repeated sha1 reuses the first file, so the
        folder never holds the same image twice; occurrence rows can share it.
        """
        import hashlib
        name = _safe_name(name)
        sha = hashlib.sha1(data).hexdigest() if data else ""
        if sub == "images" and sha and sha in sha1_to_path:
            path = sha1_to_path[sha]
            uploaded["saved"][name] = {"path": path, "size": len(data), "sha1": sha}
            return path
        dest = os.path.join(folder_path, sub, name) if sub else os.path.join(folder_path, name)
        _ensure_dir(os.path.dirname(dest))
        if os.path.exists(dest):
            stem, ext = os.path.splitext(dest)
            n = 1
            while os.path.exists(dest):
                dest = f"{stem}_{n}{ext}"
                n += 1
        with open(dest, "wb") as f:
            f.write(data)
        uploaded["files"].append(os.path.basename(dest))
        uploaded["saved"][name] = {"path": dest, "size": len(data), "sha1": sha}
        if sub == "images" and sha:
            sha1_to_path[sha] = dest
        if sub == "originals":
            uploaded["originals_saved"].append({
                "name": name, "path": dest, "size": len(data), "sha1": sha,
                "kind": _file_kind(name), "source": source or "attachment",
                "mime": _file_mime(name)})
        return dest

    def _save_doc_images(doc_name, data):
        """Extract every image from a PDF/DOCX and save it under images/."""
        from msme.receive import extract
        try:
            imgs = extract.extract_doc_images(data, doc_name, only_photos=False)
        except Exception as e:
            print(f"[archive] doc image extract failed {doc_name}: {e}")
            return
        stem = re.sub(r"[^\w-]", "_", os.path.splitext(os.path.basename(doc_name))[0])[:24]
        for k, v in imgs.items():
            if budget is not None and not budget.can_start():
                break
            name = f"doc-{stem}-{k}"
            try:
                path = _save(name, v, "images")
                w, h = extract._image_dims(v)
                uploaded["doc_images"].append({
                    "name": name, "path": path, "size": len(v),
                    "sha1": uploaded["saved"][name]["sha1"],
                    "width": w, "height": h,
                    "kind": extract._kind_from_bytes(v), "doc": doc_name})
                uploaded["images"] += 1
                if budget is not None:
                    budget.add(len(v))
            except Exception as e:
                print(f"[archive] failed to save doc image {name}: {e}")

    # email attachments: images -> images/ , pdf/docx -> originals/ , else -> root
    for name, data in (email_images or {}).items():
        try:
            low = (name or "").lower()
            if low.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tiff")):
                if budget is not None and not budget.can_start():
                    continue
                path = _save(name, data, "images")
                uploaded["images"] += 1
                if budget is not None:
                    budget.add(len(data))
            elif low.endswith((".pdf", ".docx", ".doc", ".txt", ".md")):
                _save(name, data, "originals", source="attachment")
                uploaded["originals"] += 1
                if low.endswith((".pdf", ".docx", ".doc")):
                    _save_doc_images(name, data)
            else:
                _save(name, data, "")
        except Exception as e:
            print(f"[archive] failed to save {name}: {e}")

    # extra originals passed as bytes (e.g. docs downloaded from a Box press kit)
    for name, data in (email_originals or {}).items():
        try:
            src = (origin_sources or {}).get(name) or "linked"
            _save(name, data, "originals", source=src)
            uploaded["originals"] += 1
            if (name or "").lower().endswith((".pdf", ".docx", ".doc")):
                _save_doc_images(name, data)
        except Exception as e:
            print(f"[archive] failed to save original {name}: {e}")

    # drive media kit images (download from Drive into images/)
    if drive_images and drive:
        from msme.receive.drive_fetch import _download
        for img in drive_images:
            if budget is not None and not budget.can_start():
                break
            try:
                data = _download(drive, img.get("id"))
                if data:
                    name = img.get("name") or "image"
                    path = _save(name, data, "images")
                    uploaded["images"] += 1
                    if budget is not None:
                        budget.add(len(data))
                    uploaded["drive_saved"].append({
                        "name": name, "path": path, "size": len(data),
                        "sha1": uploaded["saved"][name]["sha1"],
                        "width": int(img.get("width") or 0),
                        "height": int(img.get("height") or 0)})
            except Exception as e:
                print(f"[archive] drive image copy failed {img.get('name')}: {e}")

    # drive media kit originals (PDF/DOCX downloaded into originals/)
    if drive_originals and drive:
        from msme.receive.drive_fetch import _download, fetch_file
        for doc in drive_originals:
            if budget is not None and not budget.can_start():
                break
            try:
                mime = doc.get("mimeType") or ""
                if doc.get("googleNative") or mime.startswith("application/vnd.google-apps"):
                    # Google-native files have no media bytes: export them (text / PDF / PNG).
                    one = fetch_file(doc.get("id"))
                    data = (one.get("bytes") or b"") if one.get("ok") else b""
                    name = one.get("name") or doc.get("name") or "doc"
                else:
                    data = _download(drive, doc.get("id"))
                    name = doc.get("name") or "doc"
                if data:
                    src = "google_doc" if (doc.get("googleNative") or mime.startswith("application/vnd.google-apps")) else "drive"
                    _save(name, data, "originals", source=src)
                    uploaded["originals"] += 1
                    if (name or "").lower().endswith((".pdf", ".docx", ".doc")):
                        _save_doc_images(name, data)
            except Exception as e:
                print(f"[archive] drive original copy failed {doc.get('name')}: {e}")

    # Count unique files (sha1 dedupe may have reused a path).
    uploaded["images"] = len({v.get("path") for v in uploaded.get("saved", {}).values()
                              if v.get("path") and Path(v["path"]).parent.name == "images"})
    uploaded["originals"] = len({v.get("path") for v in uploaded.get("saved", {}).values()
                                 if v.get("path") and Path(v["path"]).parent.name == "originals"})
    return folder_path, uploaded

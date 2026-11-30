# =============================================================================
# FILE HEADER
# file    : msme/receive/asset_collect.py
# role    : Receive — complete link/image inventory rows (T-058)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : build the scope='all' rows for email_image (every image occurrence) from
#           already-fetched groups, kit metadata and doc-image details; fill archived
#           paths and info without any new network call.
# pages   : backs /api/editor/images (DB/API only)
# calls   : config, extract (dimensions + kind), media_index._resolve_path
# called  : msme/receive/pipeline.py
# amend   : metadata only — never store image bytes in SQLite. The curated rows are
#           built by media_index.py; this module is additive. Test: tests/test_asset_collect.py
# =============================================================================
"""Build the complete (scope='all') image inventory for one email.

The rows use the same shape `db.save_email_image_index` expects. Every image is
kept, including tiny/tracking ones (marked with `reason`), while `usable` mirrors
the publish rule (vector or max side >= BODY_LOGO_MIN_DIM).
"""
import hashlib
from pathlib import Path

from msme import config
from msme.receive import extract
from msme.receive import media_index


def _is_vector(name, data):
    return bool((str(name or "").lower().endswith(".svg")
                 or (data or b"").lstrip().startswith(b"<svg")))


def _row(name, source, *, src="", kind="", width=0, height=0, data=b"",
         location="", reason="", role="", mime="", cid="", alt="", title="",
         is_tracking=False, is_signature=False, is_inline=False, place=None):
    vector = _is_vector(name, data)
    if data:
        w, h = extract._image_dims(data)
        if w and h:
            width, height = w, h
        if not kind:
            kind = extract._kind_from_bytes(data, location)
    kind = kind or "unknown"
    usable = bool(vector or (max(int(width or 0), int(height or 0)) >= config.BODY_LOGO_MIN_DIM))
    row = {
        "name": name or "image",
        "src": src or "",
        "source": source or "",
        "mime": mime or _mime(name),
        "width": int(width or 0),
        "height": int(height or 0),
        "size": len(data) if data else 0,
        "sha1": hashlib.sha1(data).hexdigest() if data else "",
        "path": "",
        "kind": kind,
        "usable": usable,
        "chosen": False,
        "cid": cid or "",
        "reason": reason or "",
        "alt": (alt or "")[:300],
        "title": (title or "")[:300],
        "selection_role": role or ("logo" if kind == "logo" else "candidate"),
    }
    if place:
        row.update(place)
    return row


def _default_place(source, name=""):
    """D53 placement for a non-body image (attachment/doc/linked/gallery)."""
    try:
        from msme.receive import placement
        return placement.default_place(source, name)
    except Exception:
        return {}


def _mime(name):
    low = (name or "").lower()
    for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg"),
                      (".jpeg", "image/jpeg"), (".gif", "image/gif"),
                      (".webp", "image/webp"), (".bmp", "image/bmp"),
                      (".svg", "image/svg+xml"), (".heic", "image/heic"),
                      (".tiff", "image/tiff")):
        if low.split("?")[0].endswith(ext):
            return mime
    return ""


def rows_from_map(data_map, source, *, location="", src_map=None, reason="",
                  place_map=None):
    """Rows for a {name: bytes} group (attachments, body, asset, web, gallery, ...)."""
    src_map = src_map or {}
    place_map = place_map or {}
    out = []
    for name, data in (data_map or {}).items():
        if not data:
            continue
        if not _looks_image(name, data):
            continue
        place = place_map.get(name) or _default_place(source, name)
        out.append(_row(name, source, src=src_map.get(name, ""), data=data,
                        location=location, reason=reason, place=place))
    return out


def rows_from_kit(kit, source):
    """Rows for every image a Drive/OneDrive/Box/web kit reported (downloaded or not)."""
    if not kit:
        return []
    try:
        from msme.receive import placement
    except Exception:
        placement = None
    images = kit.get("imagesAll") or kit.get("images") or []
    out = []
    for img in images:
        if not isinstance(img, dict):
            continue
        name = img.get("name") or img.get("url") or ""
        if not name:
            continue
        data = img.get("bytes") or b""
        src = img.get("url") or (f"{source}:{img.get('id')}" if img.get("id") else "")
        kind = img.get("kind") or ""
        reason = "" if data else "not_downloaded"
        place = placement.linked(source, src) if placement else {}
        out.append(_row(name, source, src=src, kind=kind,
                        width=int(img.get("width") or 0),
                        height=int(img.get("height") or 0),
                        data=data, reason=reason,
                        is_tracking=bool(img.get("is_tracking")), place=place))
    return out


def rows_from_docs(doc_images_detail):
    """Rows for every embedded PDF/DOCX image, with its document location."""
    try:
        from msme.receive import placement
    except Exception:
        placement = None
    out = []
    for doc in doc_images_detail or []:
        fname = doc.get("file") or "document"
        for img in doc.get("images") or []:
            name = img.get("name") or "image"
            data = img.get("bytes") or b""
            loc = img.get("location") or ""
            pages = img.get("pages") or 1
            place = placement.document(fname, loc, pages) if placement else {}
            out.append(_row(
                name, "doc_embed",
                src=f"doc:{fname}#{name}",
                kind=img.get("kind") or "",
                width=int(img.get("width") or 0),
                height=int(img.get("height") or 0),
                data=data,
                location=loc,
                reason="" if data else "not_extracted",
                place=place,
            ))
    return out


def _looks_image(name, data):
    low = str(name or "").lower()
    if low.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg",
                     ".heic", ".tiff")):
        return True
    w, h = extract._image_dims(data or b"")
    return bool(w and h)


def merge(*groups):
    """Concatenate and de-duplicate image rows; a row with `size` beats metadata."""
    out, index = [], {}
    for group in groups:
        for row in group or []:
            key = (row.get("src") or row.get("name") or "",
                   row.get("sha1") or "")
            idx = index.get(key)
            if idx is None:
                index[key] = len(out)
                out.append(row)
            elif not out[idx].get("size") and row.get("size"):
                out[idx] = row
    return out


def apply_archive_paths(rows, archive_dir):
    """Fill `path` (and missing size/dims) from the archived files, no network."""
    if not archive_dir:
        return rows
    for row in rows:
        if row.get("path"):
            continue
        path = media_index._resolve_path(archive_dir, row.get("name") or "")
        if not path or not Path(path).is_file():
            continue
        row["path"] = path
        if not row.get("size"):
            try:
                data = Path(path).read_bytes()
            except Exception:
                continue
            row["size"] = len(data)
            row["sha1"] = row.get("sha1") or hashlib.sha1(data).hexdigest()
            w, h = extract._image_dims(data)
            if w and h:
                row["width"], row["height"] = w, h
                if not row.get("kind") or row.get("kind") == "unknown":
                    row["kind"] = extract._kind_from_bytes(data)
    return rows


def _apply_saved(rows, saved):
    """Keep only rows whose file really exists, with the archive's exact path."""
    out = []
    for row in rows or []:
        hit = saved.get(row.get("name") or "")
        if not hit:
            continue
        row["path"] = hit.get("path") or ""
        row["size"] = int(hit.get("size") or 0)
        row["sha1"] = hit.get("sha1") or row.get("sha1") or ""
        out.append(row)
    return out


def _saved_extra(entries, source):
    """Rows for files the archive saved without in-memory bytes (Drive/doc images)."""
    try:
        from msme.receive import placement
    except Exception:
        placement = None
    out = []
    for e in entries or []:
        name = e.get("name") or ""
        if not name:
            continue
        if source == "doc_embed":
            place = placement.document(e.get("doc") or "", "", 1) if placement else {}
            loc = "document"
        else:
            place = placement.linked(source, name) if placement else {}
            loc = "linked"
        row = _row(name, source, src=name, kind=e.get("kind") or "",
                   width=int(e.get("width") or 0), height=int(e.get("height") or 0),
                   data=b"", location=loc, place=place)
        row["path"] = e.get("path") or ""
        row["size"] = int(e.get("size") or 0)
        row["sha1"] = e.get("sha1") or ""
        out.append(row)
    return out


def build_all(model, *, files=None, media_kit=None, media_kit_source="drive",
              doc_images_detail=None,
              body_pics=None, body_logos=None, body_place=None,
              asset_pics=None, asset_logos=None,
              drive_file_pics=None, drive_file_logos=None, onedrive_images=None,
              box_images=None, web_images=None, gallery_logos=None,
              src_maps=None, archive_dir="", extra_rows=None,
              saved=None, doc_images=None, drive_saved=None, doc_all_images=None):
    """Build the stored-media rows from the archive manifest (D56).

    Only files that were actually written to `images/` become rows: the manifest
    `saved` (name -> path/size/sha1) is the single source of truth. No guessed
    paths, no metadata-only rows.
    """
    src_maps = src_maps or {}
    body_place = body_place or {}
    saved = saved or {}
    rows = []
    rows += _apply_saved(rows_from_map(files, "attachment", location="attachment"), saved)
    rows += _apply_saved(rows_from_map(body_pics, "body", src_map=src_maps.get("body"),
                                       location="body", place_map=body_place), saved)
    rows += _apply_saved(rows_from_map(body_logos, "body", src_map=src_maps.get("body"),
                                       location="body", place_map=body_place), saved)
    rows += _apply_saved(rows_from_map(asset_pics, "asset_link",
                                       src_map=src_maps.get("asset")), saved)
    rows += _apply_saved(rows_from_map(asset_logos, "asset_link",
                                       src_map=src_maps.get("asset")), saved)
    rows += _apply_saved(rows_from_map(drive_file_pics, "drive",
                                       src_map=src_maps.get("drive_file")), saved)
    rows += _apply_saved(rows_from_map(drive_file_logos, "drive",
                                       src_map=src_maps.get("drive_file")), saved)
    rows += _apply_saved(rows_from_map(onedrive_images, "onedrive"), saved)
    rows += _apply_saved(rows_from_map(box_images, "box"), saved)
    rows += _apply_saved(rows_from_map(web_images, "web",
                                       src_map=src_maps.get("web")), saved)
    rows += _apply_saved(rows_from_map(gallery_logos, "gallery", location="body"), saved)
    rows += _saved_extra(drive_saved, "drive")
    rows += _saved_extra(doc_images, "doc_embed")
    return rows


def media_collect_html(model):
    """A late import: normalize owns the HTML parse; keeps this module dependency-free."""
    from msme.receive.normalize import collect_images
    return collect_images(model) if model else []

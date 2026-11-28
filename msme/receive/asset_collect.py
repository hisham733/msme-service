# =============================================================================
# FILE HEADER
# file    : msme/receive/asset_collect.py
# role    : Receive — complete link/image inventory rows (T-058)
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : build the scope='all' rows for email_media (every image occurrence) from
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
        "dims_source": "bytes" if data and width and height else ("attr" if width and height else "none"),
        "bytes": len(data) if data else 0,
        "sha1": hashlib.sha1(data).hexdigest() if data else "",
        "path": "",
        "location": location or "",
        "kind": kind,
        "usable": usable,
        "chosen": False,
        "is_tracking": bool(is_tracking),
        "is_signature": bool(is_signature),
        "is_inline": bool(is_inline or cid),
        "cid": cid or "",
        "reason": reason or "",
        "alt": (alt or "")[:300],
        "title": (title or "")[:300],
        "role": role or ("logo" if kind == "logo" else "candidate"),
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
    """Concatenate and de-duplicate image rows; a row with bytes beats metadata."""
    out, index = [], {}
    for group in groups:
        for row in group or []:
            key = (row.get("src") or row.get("name") or "",
                   row.get("sha1") or "")
            idx = index.get(key)
            if idx is None:
                index[key] = len(out)
                out.append(row)
            elif not out[idx].get("bytes") and row.get("bytes"):
                out[idx] = row
    return out


def apply_archive_paths(rows, archive_dir):
    """Fill `path` (and missing bytes/dims) from the archived files, no network."""
    if not archive_dir:
        return rows
    for row in rows:
        if row.get("path"):
            continue
        path = media_index._resolve_path(archive_dir, row.get("name") or "")
        if not path or not Path(path).is_file():
            continue
        row["path"] = path
        if not row.get("bytes"):
            try:
                data = Path(path).read_bytes()
            except Exception:
                continue
            row["bytes"] = len(data)
            row["sha1"] = row.get("sha1") or hashlib.sha1(data).hexdigest()
            w, h = extract._image_dims(data)
            if w and h:
                row["width"], row["height"] = w, h
                row["dims_source"] = "bytes"
                if not row.get("kind") or row.get("kind") == "unknown":
                    row["kind"] = extract._kind_from_bytes(data, row.get("location") or "")
    return rows


def build_all(model, *, files=None, media_kit=None, media_kit_source="drive",
              doc_images_detail=None,
              body_pics=None, body_logos=None, body_place=None,
              asset_pics=None, asset_logos=None,
              drive_file_pics=None, drive_file_logos=None, onedrive_images=None,
              box_images=None, web_images=None, gallery_logos=None,
              src_maps=None, archive_dir="", extra_rows=None):
    """One call for the pipeline: every group -> one de-duplicated inventory."""
    src_maps = src_maps or {}
    body_place = body_place or {}
    rows = []
    rows += media_collect_html(model)
    rows += rows_from_map(files, "attachment", location="attachment")
    rows += rows_from_map(body_pics, "body", src_map=src_maps.get("body"),
                          location="body", place_map=body_place)
    rows += rows_from_map(body_logos, "body", src_map=src_maps.get("body"),
                          location="body", place_map=body_place)
    rows += rows_from_map(asset_pics, "asset_link", src_map=src_maps.get("asset"))
    rows += rows_from_map(asset_logos, "asset_link", src_map=src_maps.get("asset"))
    rows += rows_from_map(drive_file_pics, "drive", src_map=src_maps.get("drive_file"))
    rows += rows_from_map(drive_file_logos, "drive", src_map=src_maps.get("drive_file"))
    rows += rows_from_map(onedrive_images, "onedrive")
    rows += rows_from_map(box_images, "box")
    rows += rows_from_map(web_images, "web", src_map=src_maps.get("web"))
    rows += rows_from_map(gallery_logos, "gallery", location="body")
    rows += rows_from_kit(media_kit, media_kit_source or "drive")
    rows += rows_from_docs(doc_images_detail)
    if extra_rows:
        rows += list(extra_rows)
    rows = merge(rows)
    return apply_archive_paths(rows, archive_dir)


def media_collect_html(model):
    """A late import: normalize owns the HTML parse; keeps this module dependency-free."""
    from msme.receive.normalize import collect_images
    return collect_images(model) if model else []

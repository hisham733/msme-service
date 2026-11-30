#!/usr/bin/env python3
"""Reconcile all_emails/*/images/ with the email_image table (D56).

For each archived email folder:
- every image file gets one email_image row (path, size, sha1, dims, source);
- a row whose file is missing is removed;
- legacy scope='picked' media rows are removed (media picked was retired).

Usage (inside the container so /app paths resolve):
    python3 tools/reconcile_email_media.py            # dry run
    python3 tools/reconcile_email_media.py --apply    # write
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from msme import config, db  # noqa: E402
from msme.receive import archive, extract, placement  # noqa: E402


def _source_of(name):
    low = (name or "").lower()
    if low.startswith(("bodyphoto", "bodylogo")):
        return "body"
    if low.startswith("inline-"):
        return "html_img"
    if low.startswith(("webphoto", "weblogo")):
        return "web"
    if low.startswith(("assetphoto", "assetlogo")):
        return "asset_link"
    if low.startswith("attachmentlogo"):
        return "email_attachment"
    if low.startswith("doc-") or "docphoto" in low or "doclogo" in low:
        return "doc_embed"
    return "archive"


def _file_row(path, source, place=None, name=None):
    data = path.read_bytes()
    w, h = extract._image_dims(data)
    kind = extract._kind_from_bytes(data)
    usable = bool(max(w, h) >= config.BODY_LOGO_MIN_DIM)
    place = place or placement.default_place(source, name or path.name)
    row = {
        "name": name or path.name,
        "path": str(path),
        "size": len(data),
        "sha1": hashlib.sha1(data).hexdigest(),
        "width": w, "height": h,
        "kind": kind,
        "source": source,
        "mime": "",
        "usable": usable,
        "chosen": False,
    }
    row.update(place)
    return row


def _folder_message_map():
    """archive localPath -> (message_id, checklist_id)."""
    out = {}
    c = sqlite3.connect(config.SQLITE_PATH)
    c.row_factory = sqlite3.Row
    try:
        for r in c.execute("select email_id, stages from pipeline_results"):
            try:
                st = json.loads(r["stages"] or "{}")
            except Exception:
                continue
            lp = (st.get("archive") or {}).get("detail", {}).get("localPath") or ""
            if lp:
                out[os.path.realpath(lp)] = r["email_id"]
    finally:
        c.close()
    return out


def _checklist_id(message_id):
    c = sqlite3.connect(config.SQLITE_PATH)
    try:
        row = c.execute("select id from checklist where messageId=? order by id desc limit 1",
                        (message_id,)).fetchone()
        return row[0] if row else None
    finally:
        c.close()


def _delete_picked(message_id):
    c = sqlite3.connect(config.SQLITE_PATH)
    try:
        n = c.execute("delete from email_image where message_id=? and coalesce(scope,'picked')='picked'",
                      (message_id,)).rowcount
        c.commit()
        return n
    finally:
        c.close()


def _subject_map():
    """cleaned subject -> messageId (fallback for folders with no pipeline result)."""
    out = {}
    c = sqlite3.connect(config.SQLITE_PATH)
    try:
        for mid, subject in c.execute("select messageId, subject from checklist"):
            if not mid:
                continue
            key = archive._clean_subject(subject or "")
            if key:
                out.setdefault(key, mid)
    finally:
        c.close()
    return out


def _strip_version(name):
    return re.sub(r"_\d+$", "", name or "")


def reconcile(apply=False):
    import re
    root = Path(config.LOCAL_ARCHIVE_DIR)
    fmap = _folder_message_map()
    smap = _subject_map()
    stats = {"folders": 0, "messages": 0, "files": 0, "kept": 0,
             "inserted": 0, "deleted": 0, "skipped": 0, "duplicates": 0}
    # group every images/ folder by message id, then keep the richest version
    groups = {}
    for images in sorted(root.glob("**/images")):
        if not images.is_dir():
            continue
        stats["folders"] += 1
        folder = images.parent
        message_id = fmap.get(os.path.realpath(str(folder)))
        if not message_id:
            message_id = smap.get(_strip_version(folder.name))
        if not message_id:
            stats["skipped"] += 1
            print(f"SKIP no message id: {folder}")
            continue
        groups.setdefault(message_id, []).append(images)
    for message_id, dirs in groups.items():
        files_by_dir = {d: [p for p in d.iterdir() if p.is_file()] for d in dirs}
        images = max(dirs, key=lambda d: len(files_by_dir[d]))
        for dup in dirs:
            if dup is images:
                continue
            stats["duplicates"] += 1
            print(f"SKIP duplicate version: {dup.parent.name}")
        folder = images.parent
        cid = _checklist_id(message_id)
        files = {p.name: p for p in files_by_dir[images]}
        existing = db.list_email_media(message_id, scope=None)
        keep, covered = [], set()
        for r in existing:
            if (r.get("scope") or "picked") != "all":
                continue
            path = r.get("path") or ""
            name = Path(path).name if path else (r.get("name") or "")
            if name in files and Path(path).is_file():
                row = dict(r)
                row["path"] = str(files[name])
                row["size"] = row.get("size") or files[name].stat().st_size
                keep.append(row)
                covered.add(name)
                stats["kept"] += 1
        for name, p in files.items():
            if name in covered:
                continue
            old = next((r for r in existing if (r.get("name") or "") == name), None)
            place = {k: old.get(k) for k in (
                "place_index", "place_total", "place_ratio", "place_zone",
                "place_align", "place_container", "place_section",
                "place_near_text", "place_confidence")} if old else None
            keep.append(_file_row(p, _source_of(name), place=place))
            stats["inserted"] += 1
        stats["files"] += len(files)
        stats["messages"] += 1
        print(f"{'WRITE' if apply else 'DRY  '} {folder.name[:55]} files={len(files)}")
        if apply:
            db.save_email_image_index(message_id, cid, keep)
            stats["deleted"] += _delete_picked(message_id)
    print(json.dumps(stats, indent=2))
    return stats


def main():
    ap = argparse.ArgumentParser(description="Reconcile images/ with email_image (D56).")
    ap.add_argument("--apply", action="store_true", help="write; without it, dry run")
    args = ap.parse_args()
    reconcile(apply=args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

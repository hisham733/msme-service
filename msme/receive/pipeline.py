# =============================================================================
# FILE HEADER
# file    : msme/receive/pipeline.py
# role    : Receive — per-email orchestrator
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : one email -> normalize -> decide -> collect every source (the `collect` station:
#           attachments, Drive, OneDrive, Box, web, body images) -> select the article from the
#           candidate pool -> N-2 library-update check -> verify -> 14-column checklist row ->
#           local archive; records each stage for the Workflow page. Media is classified by
#           dimensions, never by file size (D24).
# pages   : n/a (the row feeds checklist.html)
# calls   : config, creds, db, decide, collect, extract, normalize, verify, library_update,
#           gallery; archive / report_link / gov_summary / asset_collect (lazy)
# called  : main.py / dashboard.py `_process_one`, scheduler.py
# amend   : stage order and row keys are the contract read by the checklist, reports and archive
#           lookups. A new stage must also call db.save_pipeline_result. Source fetching belongs in
#           `collect.py`, not here (T-059). Test: tests/test_pipeline_order.py + one live email.
# =============================================================================
"""Pipeline: process one email end-to-end -> checklist row.

Flow:
    Decide -> collect sources (`collect.run`) -> extract -> logo scan
        -> library-update check (N-2, skips verify/filter/reply on a hit)
        -> verify -> build 14-col checklist row -> archive to PC.

Example of what this returns (the checklist row):
    {
      "subject": "Fwd: [PRESS RELEASE] MALAYSIA'S EXPORTS ...",
      "threadId": "1a0c6a780d5e67d8",
      "date": "Tue, 22 Se",
      "folderId": "",                      # local archive, not Drive
      "folderUrl": "",
      "articleFile": "MALAYSIAS-EXPORTS-....md",
      "hasArticle": "true", "hasPic": "true", "hasLogo": "true",
      "hasLogoInArticle": "true", "hasImageInArticle": "true",
      "subjectMatch": "true", "subjectScore": "85", "readyToFilter": "true",
    }
"""
import hashlib
import os
import re

from msme import config, creds, db, settings_store
from msme.filtering import filter as filter_judge
from msme.filtering import filter_log
from msme.receive import (
    collect,
    decide,
    extract,
    gallery,
    normalize,
    verify,
)
from msme.receive.collect import image_ext as _ext_for
from msme.receive.collect import key_tokens as _key_tokens
from msme.receive.collect import norm_text as _norm_text


def _ai_ok(tokens, verdict):
    """True only if the AI produced a real verdict (tokens used + a hasArticle value).

    An empty verdict with 0 tokens means the provider failed — NOT "no article".

    Example:
        _ai_ok({"total": 0}, {"hasArticle": None})   # -> False  (AI failed)
        _ai_ok({"total": 500}, {"hasArticle": True}) # -> True
    """
    try:
        total = int((tokens or {}).get("total", 0) or 0)
    except Exception:
        total = 0
    return total > 0 and isinstance(verdict, dict) and verdict.get("hasArticle") is not None


class AIError(RuntimeError):
    """Raised when the AI provider failed to produce a verdict.

    This is NOT "no article" — it means the model call failed (out of balance,
    invalid key, unreachable, or empty output). The caller must NOT treat it as a
    rejection and must NOT send a reply to the sender.
    """


def _usable_doc_logo(doc_images_detail):
    """True when a document contains a logo that is actually usable (N-1 option B).

    A 40x20 letterhead icon is a ``logo`` in the classifier but is not usable;
    a vector header logo or a raster logo with max side >= BODY_LOGO_MIN_DIM is.
    """
    for doc in doc_images_detail or []:
        for image in doc.get("images") or []:
            if image.get("kind") != "logo":
                continue
            if image.get("vector"):
                return True
            try:
                if max(int(image.get("width") or 0),
                       int(image.get("height") or 0)) >= config.BODY_LOGO_MIN_DIM:
                    return True
            except (TypeError, ValueError):
                continue
    return False


def _usable_logo_files(model, files):
    """True when a logo-named attachment is usable (raster >= 200 px or SVG)."""
    for att in model.get("attachments", []):
        name = str(att.get("filename") or "")
        if "logo" not in name.lower():
            continue
        data = files.get(name) or b""
        if not data:
            continue
        if name.lower().endswith(".svg"):
            return True                      # vector: scalable, no pixel floor
        w, h = extract._image_dims(data)
        if max(w, h) >= config.BODY_LOGO_MIN_DIM:
            return True
    return False


def _gallery_filenames(model, files, media_kit):
    """Attachment + Drive media-kit filenames passed to the gallery matcher."""
    names = [a.get("filename") or "" for a in model.get("attachments", [])]
    names += list(files.keys())
    if media_kit:
        names += [i.get("name") or "" for i in media_kit.get("images", [])]
        names += [i.get("name") or "" for i in media_kit.get("originals", [])]
    out = []
    for name in names:
        if name and name not in out:
            out.append(name)
    return out


def _image_names(files, min_bytes=0):
    """Return filenames that look like images (png/jpg/gif/webp/bmp/svg).

    `min_bytes`: only count files at least this big — tiny KB-range images
    (social-media logos, email signature icons) are excluded so they don't
    count as real article photos.

    Example:
        _image_names({"a.pdf": b"..", "photo.jpg": b"x"*500000})
        -> ["photo.jpg"]   (passes with min_bytes=100_000)
    """
    return [n for n in files
            if n.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"))
            and len(files[n]) >= min_bytes]


def _subject_match_basis(subject, headline, body_text, source_name=""):
    """Deterministic subject↔source check (D10).

    Returns ("exact", 1.0), ("coverage", ratio) or (None, 0). The subject may be
    a label ("PRESS STATEMENT ON…"); compare it with the headline, the first
    paragraph after the headline, the raw article head and the attachment name.
    """
    ns = _norm_text(subject)
    if len(ns) < 20:
        return None, 0.0
    raw = body_text or ""
    if ns in _norm_text((raw[:2000] or "") + " " + (source_name or "")):
        return "exact", 1.0
    idx = -1
    if headline:
        idx = raw.lower().find((headline or "").lower()[:60])
    if idx >= 0:
        first = raw[idx + len(headline): idx + len(headline) + 1200]
    else:
        first = raw[:1200]
    source = " ".join([headline or "", first, source_name or ""])
    ks = _key_tokens(subject)
    ka = _key_tokens(source)
    if len(ks) >= 2:
        coverage = len(ks & ka) / len(ks)
        if coverage >= 0.60:
            return "coverage", coverage
    return None, 0.0

def _emit(trace, stage, status, detail):
    """Send one stage result to an optional live-trace callback (lab page)."""
    if not trace:
        return
    try:
        trace(stage, status, detail)
    except Exception as e:
        print(f"[pipeline] trace callback failed for {stage}: {e}")


def _save_asset_inventory(model, *, files=None, media_kit=None, media_kit_source="drive",
                          doc_images_detail=None,
                          body_pics=None, body_logos=None, body_place=None,
                          asset_pics=None,
                          asset_logos=None, drive_file_pics=None, drive_file_logos=None,
                          onedrive_images=None, box_images=None, web_images=None,
                          gallery_logos=None, src_maps=None, archive_dir="",
                          extra_rows=None, dry_run=False, saved=None,
                          doc_images=None, drive_saved=None, doc_all_images=None):
    """D56: persist one row per stored image (from the archive manifest)."""
    if dry_run or saved is None:
        return []
    try:
        from msme.receive import asset_collect
        rows = asset_collect.build_all(
            model, files=files, media_kit=media_kit,
            media_kit_source=media_kit_source,
            doc_images_detail=doc_images_detail,
            body_pics=body_pics, body_logos=body_logos, body_place=body_place,
            asset_pics=asset_pics, asset_logos=asset_logos,
            drive_file_pics=drive_file_pics, drive_file_logos=drive_file_logos,
            onedrive_images=onedrive_images, box_images=box_images,
            web_images=web_images, gallery_logos=gallery_logos,
            src_maps=src_maps, archive_dir=archive_dir, extra_rows=extra_rows,
            saved=saved, doc_images=doc_images, drive_saved=drive_saved,
            doc_all_images=doc_all_images)
        db.save_email_image_index(model.get("messageId", ""), None, rows)
        return rows
    except Exception as e:  # noqa: BLE001 — the inventory must not fail the run
        print(f"[pipeline] asset inventory failed: {e}")
        return []


def _save_file_inventory(model, originals_saved=None, dry_run=False):
    """D60: persist one row per archived non-image original."""
    if dry_run or not originals_saved:
        return []
    try:
        db.save_email_file_index(model.get("messageId", ""), None, originals_saved)
        return originals_saved
    except Exception as e:  # noqa: BLE001 — must not fail the run
        print(f"[pipeline] file inventory failed: {e}")
        return []


def _model_summary(model):
    """A compact, safe summary of the normalized email for the Workflow Lab."""
    return {
        "subject": model.get("subject", ""),
        "from": model.get("from", ""),
        "date": model.get("date", ""),
        "threadId": model.get("threadId", ""),
        "messageId": model.get("messageId", ""),
        "attachments": [
            {"filename": a.get("filename", ""), "mimeType": a.get("mimeType", ""),
             "size": a.get("size", 0)}
            for a in model.get("attachments", [])
        ],
        "linksFound": model.get("linksFound", []),
        "bodyTextLen": len(model.get("bodyText", "") or ""),
        "cleanBodyLen": len(model.get("cleanBody", "") or ""),
        "bodyPreview": (model.get("cleanBody", "") or "")[:700],
    }


def process_email(service, email_id, run_id=None, dry_run=False, trace=None, prompt_version=None,
                  client=None, capture_text=False):
    """Process one email and return the checklist row. Logs run + errors to db.

    `run_id` is supplied by the HTTP callers so one run has one row and the final
    status (success | needs_human | error) lands on it. The scheduler omits it.

    `dry_run=True` (Workflow Lab) skips every write: no run log, no pipeline
    result, no archive, no reply. `trace` receives (stage, status, detail) as
    each stage completes.

    Example:
        row = pipeline.process_email(gmail_service, "1a0ea6d2dad4b996")
        row["hasArticle"]  # -> "true"
        row.get("_status") # -> None | "needs_human"
    """
    model = normalize.build_email_model(service, email_id)
    _emit(trace, "normalize", "done", _model_summary(model))
    try:
        from msme.llm import LLMClient
        _lc = LLMClient()
        _model = _lc.provider + "/" + _lc.model
    except Exception:
        _model = "unknown"
    if dry_run:
        run_id = run_id or ("lab-" + str(email_id))
    elif not run_id:
        run_id = db.log_run_start(email_id, model.get("subject", ""), model=_model)
    else:
        try:
            db.set_run_subject(run_id, model.get("subject", ""))
        except Exception:
            pass
    try:
        return _run_pipeline(service, email_id, model, run_id, dry_run=dry_run, trace=trace,
                             prompt_version=prompt_version, client=client,
                             capture_text=capture_text)
    except AIError as e:
        if not dry_run:
            db.log_run_end(run_id, "ai_error", str(e), model=_model)
        raise
    except Exception as e:
        if not dry_run:
            db.log_run_end(run_id, "error", str(e), model=_model)
        raise


def process_model(model, service=None, run_id=None, dry_run=True, trace=None, client=None,
                  prompt_version=None, capture_text=False):
    """Run the stages on an already-normalized model (Workflow Lab / tests).

    This bypasses Gmail: the caller supplies a model built by
    `normalize.build_email_model(..., message=...)` or a sample. Defaults to a
    dry run so nothing is written.
    """
    if dry_run:
        run_id = run_id or ("lab-" + str(model.get("messageId", "sample")))
    elif not run_id:
        run_id = db.log_run_start(model.get("messageId", ""), model.get("subject", ""))
    return _run_pipeline(service, model.get("messageId", ""), model, run_id,
                         dry_run=dry_run, trace=trace, client=client,
                         prompt_version=prompt_version, capture_text=capture_text)


def _run_pipeline(service, email_id, model, run_id, dry_run=False, trace=None, client=None,
                  prompt_version=None, capture_text=False):
    """Execute all stages for one email and collect a `stages` trace.

    The `stages` dict powers the Workflow page ("recent runs" detail):
    each entry is {status, detail} describing what happened at that step.
    `dry_run` skips DB writes, the archive and replies; `trace` streams stages.
    """
    from msme.llm import get_token_tally, reset_token_tally
    reset_token_tally()
    stages = {}
    subject = model.get("subject", "")
    # Record the received email's envelope early; a later AI/archive failure must not lose it.
    if not dry_run:
        try:
            db.save_email(model)
        except Exception as e:
            print(f"[pipeline] save_email failed: {e}")
        # T-058: the complete link inventory is parse-only and saved immediately,
        # so even a later ai_error / needs_human keeps it.
        try:
            _links = normalize.collect_links(model)
            db.save_email_link_index(model.get("messageId", ""), None, _links)
            stages["assets"] = {"status": "done", "detail": {"links": len(_links)}}
        except Exception as e:  # noqa: BLE001
            stages["assets"] = {"status": "error", "detail": {"error": str(e)[:300]}}
    try:
        web_mode = str(settings_store.get("WEB_FETCH_MODE") or config.WEB_FETCH_MODE or "probe").strip().lower()
    except Exception:
        web_mode = "probe"
    if web_mode not in ("off", "known", "probe"):
        web_mode = "probe"
    web_allowed = web_mode != "off"
    try:
        auto_filter = bool(settings_store.get("ENABLE_AUTO_FILTER"))
    except Exception:
        auto_filter = config.ENABLE_AUTO_FILTER

    # 1) Decide — AI picks which attachment is the press release + any link.
    decision = decide.decide(model, client=client, prompt_version=prompt_version)
    chosen_name = decision.get("chosenFileName", "") or ""
    chosen_type = decision.get("chosenDocType", "none") or "none"
    stages["decide"] = {
        "status": "done",
        "detail": {
            "chosenAttachmentKey": decision.get("chosenAttachmentKey", ""),
            "chosenFileName": chosen_name,
            "chosenDocType": chosen_type,
            "isEnglish": decision.get("isEnglish"),
            "imagesAvailable": decision.get("imagesAvailable"),
            "linkToFetch": decision.get("linkToFetch", ""),
            "confidence": decision.get("confidence"),
            "reason": decision.get("reason", ""),
        },
    }
    _emit(trace, "decide", "done", stages["decide"]["detail"])

    # 2-3) Collection station: every source, then the ranked candidate pool.
    #       The stage names, order and trace events are unchanged (T-059).
    c = collect.run(
        model, decision, service=service, stages=stages,
        emit=lambda stage, status, detail: _emit(trace, stage, status, detail),
        web_allowed=web_allowed, web_mode=web_mode,
    )
    files, attachment_failures = c.files, c.attachment_failures
    attachment_text = c.attachment_text
    candidates, ranked_candidates = c.candidates, c.ranked_candidates
    media_kit, media_kit_formatted = c.media_kit, c.media_kit_formatted
    media_source, drive_logo = c.media_source, c.drive_logo
    drive_release_name, embed_images = c.drive_release_name, c.embed_images
    drive_file_pics, drive_file_logos = c.drive_file_pics, c.drive_file_logos
    drive_file_image_src = c.drive_file_image_src
    box_images, box_originals = c.box_images, c.box_originals
    onedrive_images, onedrive_originals = c.onedrive_images, c.onedrive_originals
    web_images, web_logos = c.web_images, c.web_logos
    web_image_src = c.web_image_src
    body_pics, body_logos = c.body_pics, c.body_logos
    body_image_src = c.body_image_src
    asset_pics, asset_logos = c.asset_pics, c.asset_logos
    asset_image_src = c.asset_image_src
    _asset_extra = c.asset_extra
    needs_human, needs_human_reason = c.needs_human, c.needs_human_reason

    extraction = extract.extract(
        model, attachment_text, drive_media=media_kit_formatted, drive_logo=drive_logo,
        candidates=ranked_candidates, client=client, prompt_version=prompt_version,
    )
    body_text = str(extraction.get("bodyText", "") or "").strip()
    # Fallback: if the extract AI returned nothing but we DID read a candidate,
    # keep that real text instead of discarding it.
    extract_fallback = ""
    chosen_label = str(extraction.get("chosenCandidate", "") or "").strip()
    chosen_cand = next((c for c in ranked_candidates if c.get("label") == chosen_label), None)
    if not body_text and chosen_cand:
        body_text = chosen_cand["text"].strip()
        extract_fallback = f"candidate:{chosen_cand['source']}"
    if not body_text and attachment_text:
        body_text = attachment_text.strip()
        extract_fallback = "attachment_text"
    if chosen_label == "email_body":
        article_source = "email_body"
    elif chosen_cand:
        article_source = chosen_cand["source"]
    else:
        article_source = str(extraction.get("articleSource", "uncertain") or "uncertain")
    # A blocked source is not fatal when the body or another candidate supplied
    # the article. Keep needs_human only when the AI still cannot find one.
    if needs_human and body_text and not extraction.get("needsHumanFetch"):
        stages["collect"]["detail"]["clearedNeedsHuman"] = needs_human_reason
        needs_human = False
        needs_human_reason = ""
    # The extract agent is text-only: it cannot see images, and it hallucinates
    # "logo in article" for emails that contain no article at all (e.g. a pitch
    # whose real article is behind an unfetched Drive link). Only trust its
    # logo/image flags when we actually retrieved article text.
    ai_logo = extraction.get("hasLogoInArticle") in (True, "true", "True") and bool(body_text)
    ai_image = extraction.get("hasImageInArticle") in (True, "true", "True") and bool(body_text)
    stages["extract"] = {
        "status": "done",
        "detail": {
            "articleSource": article_source,
            "chosenCandidate": chosen_label,
            "chosenName": (chosen_cand or {}).get("name", ""),
            "bodyTextLen": len(body_text),
            "fallback": extract_fallback,
            "hasLogoInArticle": ai_logo,
            "hasImageInArticle": ai_image,
            "needsHumanFetch": extraction.get("needsHumanFetch"),
            "confidence": extraction.get("confidence"),
            "evidence": extraction.get("evidence", ""),
            "bodyTextPreview": body_text[:200],
        },
    }
    if capture_text:
        stages["extract"]["detail"]["bodyText"] = body_text
    _emit(trace, "extract", "done", stages["extract"]["detail"])

    # 4) Logo flags — signals that a logo/photo exists. The deterministic
    #    classifier (classify_doc_images) reads real image dimensions from the
    #    PDF/DOCX, so a small badge is "logo" and a large image is "photo" —
    #    no more guessing from a raw byte pattern.
    #   docLogo      : a LOGO image embedded in the attachment doc
    #   docPhoto     : a PHOTO/hero image embedded in the attachment doc
    #   visionLogo   : (optional) AI vision call on an image — not wired yet
    #   aiLogo       : kept for the verify prompt (set from docLogo; the text-only
    #                  extract agent cannot see images, so we do not trust its guess)
    #   hasLogoFile  : true only if an ATTACHMENT FILE NAME contains "logo".
    #                  hasLogo (row) also counts body/asset-link logos (D9).
    doc_logo = False
    doc_photo = False
    doc_images_detail = []
    for name, data in files.items():
        if name.lower().endswith((".pdf", ".docx", ".doc")):
            info = extract.classify_doc_images(data, name)
            doc_images_detail.append({"file": name, "hasImage": info["has_image"],
                                      "images": info["images"],
                                      "truncated": info.get("truncated", False)})
            if info["has_logo"]:
                doc_logo = True
            if info["has_photo"]:
                doc_photo = True
    # Merge Drive media-kit doc signals (position-aware classifier already ran
    # during fetch_media_kit) so a header logo in a Drive DOCX also counts.
    if media_kit:
        doc_images_detail += media_kit.get("docImageDetails", [])
        doc_logo = doc_logo or media_kit.get("docLogos", False)
        doc_photo = doc_photo or media_kit.get("docPhotos", False)
    # The extract AI is text-only and cannot see images — replace its guess with
    # the deterministic doc-level signals (Option D).
    ai_logo = doc_logo or bool(ai_logo)
    vision_logo = False
    # hasLogo column = filename check OR a standalone attachment image that
    # classifies as a logo (e.g. Jobstreet's inline_image 1033x275 PNG).
    has_logo_file = any("logo" in (a.get("filename") or "").lower() for a in model.get("attachments", []))
    attachment_logos = {}
    _al_n = 0
    for _name, _data in files.items():
        _w, _h = extract._image_dims(_data)
        if _w <= 0 or _h <= 0:
            continue
        if extract._kind_from_bytes(_data) == "logo" and max(_w, _h) >= config.BODY_LOGO_MIN_DIM:
            _al_n += 1
            attachment_logos[f"attachmentlogo-{_al_n}{_ext_for(_data)}"] = _data
    stages["logo_scan"] = {
        "status": "done",
        "detail": {
            "docLogo": doc_logo,
            "docPhoto": doc_photo,
            "visionLogo": vision_logo,
            "aiLogo": ai_logo,
            "hasLogoFile": has_logo_file,
            "attachmentLogos": list(attachment_logos),
            "docImages": doc_images_detail,
        },
    }
    _emit(trace, "logo_scan", "done", stages["logo_scan"]["detail"])

    # 5) Verify — the AI turns everything into the final checklist verdict.
    # Only images >= MIN_IMAGE_BYTES (MB-range) count as pics (KB-range email logos don't).
    # hasPic = real photo IMAGE FILES present: either attached to the email OR
    # in the Drive media kit (both get downloaded to the local images/ folder).
    # Images embedded inside the article PDF/DOCX are NOT hasPic — they are
    # hasImageInArticle (driven by docPhoto).
    real_image_names = _image_names(files, config.MIN_IMAGE_BYTES)
    # Drive media-kit image files that are actual photos (not logos) AND at
    # least MIN_IMAGE_BYTES (MB-range) — small logo/social thumbnails don't count.
    drive_kit_pics = []
    if media_kit:
        for _img in media_kit.get("images", []):
            _n = (_img.get("name") or "").lower()
            if "logo" not in _n and int(_img.get("size", 0) or 0) >= config.MIN_IMAGE_BYTES:
                drive_kit_pics.append(_img["name"])
    embed_pics = [n for n, b in embed_images.items() if len(b) >= config.MIN_IMAGE_BYTES]
    box_pics = [n for n, b in box_images.items() if len(b) >= config.MIN_IMAGE_BYTES]
    body_pic_names = list(body_pics)
    body_logo_names = list(body_logos)
    asset_pic_names = list(asset_pics)
    asset_logo_names = list(asset_logos)
    drive_file_pic_names = list(drive_file_pics)
    drive_file_logo_names = list(drive_file_logos)
    web_pic_names = list(web_images)
    web_logo_names = list(web_logos)
    attachment_logo_names = list(attachment_logos)
    has_pic = (bool(real_image_names) or bool(drive_kit_pics) or bool(embed_pics)
               or bool(box_pics) or bool(body_pic_names) or bool(asset_pic_names)
               or bool(drive_file_pic_names) or bool(web_pic_names))
    has_logo = (bool(has_logo_file) or bool(attachment_logo_names)
                or bool(body_logo_names) or bool(asset_logo_names)
                or bool(drive_file_logo_names))
    # N-1 option B: a logo only counts as USABLE when it is vector or its max
    # side is >= BODY_LOGO_MIN_DIM. A 40x20 icon or a tiny logo-named file is
    # still a factual hasLogo, but it must not suppress the gallery.
    doc_logo_usable = _usable_doc_logo(doc_images_detail)
    has_logo_file_usable = _usable_logo_files(model, files)
    has_usable_logo = (bool(attachment_logo_names) or bool(body_logo_names)
                       or bool(asset_logo_names) or bool(drive_file_logo_names)
                       or doc_logo_usable or has_logo_file_usable)
    ai_logo = doc_logo_usable or bool(ai_logo)

    # N-2 library update — an email that only distributes a logo/building photo
    # is a gallery update, not "no article". Detect before the N-1 gallery and
    # Verify so the wrong paths (gallery match, verify, filter, reply, archive)
    # never run for it.
    _lu = None
    try:
        from msme.receive import library_update
        _lu = library_update.classify({
            "subject": model.get("subject", ""),
            "raw_body": model.get("bodyText") or model.get("cleanBody") or "",
            "body_text": body_text,
            "candidates": ranked_candidates,
            "decision": decision,
            "attachments": model.get("attachments", []),
            "files": files,
            "needs_human": needs_human,
            "media": {"hasPic": has_pic, "hasLogo": has_logo,
                      "docLogo": doc_logo, "docPhoto": doc_photo},
            "from_email": model.get("fromEmail", ""),
            "from_name": model.get("fromName", ""),
            "message_id": model.get("messageId", ""),
            "date": model.get("date", ""),
        })
    except Exception as e:  # noqa: BLE001 — a detector error must not fail the run
        stages["library_update"] = {"status": "error", "detail": {"error": str(e)[:300]}}
        _emit(trace, "library_update", "error", stages["library_update"]["detail"])
        print(f"[pipeline] library_update detect error: {e}")

    if _lu:
        _stored = {}
        if not dry_run:
            try:
                _stored = library_update.store_update(_lu, dry_run=False)
            except Exception as e:  # noqa: BLE001 — a store error must not fail the run
                print(f"[pipeline] library_update store failed: {e}")
                _stored = {"error": str(e)[:300]}
        stages["library_update"] = {"status": "done", "detail": {
            "brand": _lu.get("brand", ""),
            "confidence": _lu.get("confidence", ""),
            "files": len(_lu.get("files") or {}),
            "store": _stored,
        }}
        _emit(trace, "library_update", "done", stages["library_update"]["detail"])
        print(f"[pipeline] library_update brand={_lu.get('brand') or '(unknown)'} "
              f"files={len(_lu.get('files') or {})} promoted={_stored.get('promoted', 0)}")
        # T-058: keep the full link/image inventory even on this early exit.
        _inv = _save_asset_inventory(
            model, **c.inventory_kwargs(doc_images_detail=doc_images_detail),
            dry_run=dry_run)
        _prev_links = stages.get("assets", {}).get("detail", {}).get("links", 0)
        stages["assets"] = {"status": "done", "detail": {
            "links": _prev_links if isinstance(_prev_links, int) else 0,
            "images": len(_inv)}}
        # Skip verify/filter/archive/reply: build the row inline and return.
        lu_row = {
            "subject": model["subject"],
            "threadId": model.get("threadId", ""),
            "messageId": model.get("messageId", ""),
            "rfc822MessageId": model.get("rfc822MessageId", ""),
            "date": model.get("date", "")[:10],
            "folderId": "", "folderUrl": "",
            "articleFile": "",
            "hasArticle": "false",
            "hasPic": "true" if has_pic else "false",
            "hasLogo": "true" if has_logo else "false",
            "hasUsableLogo": "true" if has_usable_logo else "false",
            "hasLogoInArticle": "false",
            "hasImageInArticle": "false",
            "subjectMatch": "false",
            "subjectScore": "0",
            "readyToFilter": "false",
            "emailType": "library_update",
        }
        lu_row["_runId"] = run_id
        if not dry_run:
            db.save_pipeline_result(run_id, email_id, model["subject"], stages, lu_row)
            db.log_run_end(run_id, "success")
        return lu_row

    # N-1 gallery — only with an article and no usable image. The stage never
    # fails the run: a miss continues to the normal ask email.
    gallery_logos = {}
    if not config.GALLERY_ENABLED:
        stages["gallery"] = {"status": "skipped",
                             "detail": {"reason": "GALLERY_ENABLED=false"}}
    elif not body_text:
        stages["gallery"] = {"status": "skipped", "detail": {"reason": "no article"}}
    elif has_pic or has_usable_logo or doc_photo:
        stages["gallery"] = {"status": "skipped", "detail": {
            "reason": "usable image present",
            "hasPic": has_pic, "hasUsableLogo": has_usable_logo,
            "docPhoto": doc_photo}}
    else:
        try:
            index = gallery.load_index()
            result = gallery.match({
                "subject": model.get("subject", ""),
                "from_name": model.get("fromName", ""),
                "from_email": model.get("fromEmail", ""),
                "filenames": _gallery_filenames(model, files, media_kit),
                "body": body_text,
            }, index)
            if result.get("status") == "hit":
                picked = gallery.pick(result["detail"])
                gallery_logos[picked["name"]] = picked["bytes"]
                has_usable_logo = True
                has_logo = True
                stages["gallery"] = {"status": "hit", "detail": result["detail"]}
                print(f"[gallery] hit {result['detail'].get('brand')} "
                      f"tier={result['detail'].get('tier')} file={picked['name']}")
            else:
                stages["gallery"] = {"status": "miss",
                                     "detail": result.get("detail", {})}
        except Exception as e:  # noqa: BLE001 — a gallery error must not fail the run
            stages["gallery"] = {"status": "error", "detail": {"error": str(e)[:300]}}
            print(f"[gallery] error: {e}")
    _emit(trace, "gallery", stages["gallery"]["status"], stages["gallery"]["detail"])
    stages["logo_scan"]["detail"]["hasUsableLogo"] = has_usable_logo
    stages["logo_scan"]["detail"]["docLogoUsable"] = doc_logo_usable

    flags = {
        "hasPic": has_pic,
        "hasLogo": has_usable_logo,
        "docLogo": doc_logo_usable,
        "docPhoto": doc_photo,
        "visionLogo": vision_logo,
        "aiLogo": ai_logo,
        "aiImage": ai_image,
        "hasLogoFile": has_logo_file_usable,
        "hasUsableLogo": has_usable_logo,
    }
    # Body/asset LOGOS are not "images in the article" (they are standalone
    # assets); flags.hasLogo carries them. Only photos/doc images go to verify.
    image_names = (list(real_image_names) + body_pic_names + asset_pic_names
                   + drive_file_pic_names + web_pic_names)
    if media_kit:
        image_names += [i["name"] for i in media_kit.get("images", [])]
    article = {
        "subject": model["subject"],
        "from": model["from"],
        "date": model["date"],
        "bodyText": body_text,
    }
    verdict = verify.verify(article, image_names, flags, evidence=extraction.get("evidence", ""),
                             client=client, prompt_version=prompt_version)
    # D10: a label subject ("PRESS STATEMENT ON …") may not resemble the
    # headline. Accept it when it appears verbatim in the article head/filename,
    # or when ≥60% of its key tokens appear in headline + first paragraph.
    subject_source = ((chosen_cand or {}).get("name") or chosen_name
                      or drive_release_name)
    match_basis, match_cov = _subject_match_basis(
        model.get("subject", ""), verdict.get("headline", ""), body_text, subject_source
    )
    if match_basis:
        verdict["subjectMatch"] = True
        try:
            _ai_score = int(verdict.get("subjectScore") or 0)
        except Exception:
            _ai_score = 0
        if match_basis == "exact":
            verdict["subjectScore"] = max(_ai_score, 85)
        else:
            verdict["subjectScore"] = max(_ai_score, min(95, round(70 + 25 * match_cov)))
    # Deterministic evidence wins: the AI is text-only and cannot see a raster or
    # vector logo inside the document. If classify_doc_images found one, the
    # checklist must say so (verify._finalize only downgrades today).
    if verdict.get("hasArticle"):
        if doc_logo_usable:
            verdict["hasLogoInArticle"] = True
        if doc_photo:
            verdict["hasImageInArticle"] = True
    # Recompute readyToFilter after the deterministic overrides above; the AI
    # computed it from the original (possibly wrong) subject score / flags.
    _media_asset = (has_pic or has_usable_logo or bool(doc_photo)
                    or bool(verdict.get("hasLogoInArticle"))
                    or bool(verdict.get("hasImageInArticle")))
    try:
        _final_score = int(verdict.get("subjectScore") or 0)
    except Exception:
        _final_score = 0
    verdict["readyToFilter"] = bool(verdict.get("hasArticle") and _media_asset and _final_score > 60)
    stages["verify"] = {
        "status": "done",
        "detail": {
            "headline": verdict.get("headline", ""),
            "subjectMatch": verdict.get("subjectMatch"),
            "subjectScore": verdict.get("subjectScore"),
            "subjectMatchBasis": match_basis or "",
            "subjectCoverage": round(match_cov, 2) if match_basis else None,
            "hasArticle": verdict.get("hasArticle"),
            "hasPic": verdict.get("hasPic"),
            "hasLogo": verdict.get("hasLogo"),
            "hasLogoInArticle": verdict.get("hasLogoInArticle"),
            "hasImageInArticle": verdict.get("hasImageInArticle"),
            "readyToFilter": verdict.get("readyToFilter"),
            "reason": verdict.get("reason", ""),
        },
    }
    if needs_human:
        verdict["hasArticle"] = False
        verdict["readyToFilter"] = False
        verdict["reason"] = needs_human_reason or verdict.get("reason", "")
        stages["verify"]["detail"].update({
            "hasArticle": False,
            "readyToFilter": False,
            "reason": verdict["reason"],
            "needsHumanFetch": True,
        })
        stages["needs_human"] = {
            "status": "blocked",
            "detail": {"reason": needs_human_reason},
        }
        _emit(trace, "needs_human", "blocked", stages["needs_human"]["detail"])
    _emit(trace, "verify", "done", stages["verify"]["detail"])
    print(f"[pipeline] email={email_id} body_len={len(body_text)} "
          f"doc_logo={doc_logo} ai_logo={ai_logo} verdict_article={verdict.get('hasArticle')} "
          f"verdict_match={verdict.get('subjectMatch')} score={verdict.get('subjectScore')}")

    # Token usage across the 3 AI calls + which model/provider ran.
    tokens = get_token_tally()
    try:
        from msme.llm import LLMClient
        _lc = LLMClient()
        tokens["model"] = _lc.provider + "/" + _lc.model
    except Exception:
        tokens["model"] = "unknown"
    stages["tokens"] = {"status": "done", "detail": tokens}
    _emit(trace, "tokens", "done", tokens)

    # --- AI-failure guard: an empty verdict (0 tokens / no hasArticle) is NOT
    # "no article" — it means the AI provider failed. Fail loudly: mark the run
    # as ai_error, build no checklist row, and never send a rejection reply.
    if not _ai_ok(tokens, verdict):
        try:
            from msme import llm as _llm
            _err = _llm.last_error()
        except Exception:
            _err = {"error": "", "status": None}
        msg = ("AI provider returned no verdict (out of balance, invalid key, "
               "unreachable, or empty output)")
        if _err.get("error"):
            msg += f": {_err['error']}"
        vd = stages.get("verify", {}).get("detail", {})
        vd["error"] = msg
        stages["verify"] = {"status": "error", "detail": vd}
        stages["ai_error"] = {
            "status": "error",
            "detail": {"error": msg, "tokens": tokens,
                       "provider_status": _err.get("status")},
        }
        _emit(trace, "ai_error", "error", stages["ai_error"]["detail"])
        if not dry_run:
            db.save_pipeline_result(run_id, email_id, subject, stages, {}, status="error")
            db.log_run_end(run_id, "ai_error", msg, model=tokens.get("model", ""))
            _inv = _save_asset_inventory(
                model, **c.inventory_kwargs(doc_images_detail=doc_images_detail,
                                            gallery_logos=gallery_logos),
                dry_run=dry_run)
            _prev_links = stages.get("assets", {}).get("detail", {}).get("links", 0)
            stages["assets"] = {"status": "done", "detail": {
                "links": _prev_links if isinstance(_prev_links, int) else 0,
                "images": len(_inv)}}
        raise AIError(msg)

    # 6) Build checklist row (14 cols)
    headline = str(verdict.get("headline", "") or "")
    article_name = re.sub(r"[^\w\s-]", "", headline).replace(" ", "-") or "article"
    article_name = re.sub(r"-+", "-", article_name).strip("-")[:80]

    # 7) Archive to PC: a folder named after the subject containing the article,
    #    images/, and originals/ (PDF/DOCX). No Google Drive upload.
    folder_id = ""
    folder_url = ""
    local_path = ""
    uploaded = {}
    if needs_human:
        # The real source was never fetched — do not archive the cover note as
        # if it were an article. The run is marked needs_human instead.
        stages["archive"] = {
            "status": "skipped",
            "detail": {"reason": "source not fetched — needs human", "why": needs_human_reason},
        }
    elif dry_run:
        _all_media = {**files, **embed_images, **box_images, **body_pics, **body_logos,
                      **asset_pics, **asset_logos, **drive_file_pics,
                      **drive_file_logos, **onedrive_images,
                      **web_images, **web_logos, **attachment_logos, **gallery_logos}
        _img_ext = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".heic", ".tiff")
        _doc_ext = (".pdf", ".docx", ".doc", ".txt", ".md")
        try:
            from msme.receive import archive as _archive
            _folder = _archive._clean_subject(model.get("subject", "")) or "article"
        except Exception:
            _folder = "article"
        stages["archive"] = {
            "status": "preview",
            "detail": {
                "dryRun": True,
                "wouldWrite": os.path.join(config.LOCAL_ARCHIVE_DIR, _folder),
                "folderName": _folder,
                "articleFile": (article_name or "article") + ".md",
                "images": [n for n in _all_media if n.lower().endswith(_img_ext)],
                "originals": ([n for n in _all_media if n.lower().endswith(_doc_ext)]
                              + list(box_originals) + list(onedrive_originals)),
            },
        }
    else:
        try:
            from msme.receive import archive
            folder_path, uploaded = archive.archive_email(
                model,
                body_text,
                article_name,
                email_images={**files, **box_images, **body_pics, **body_logos,
                             **asset_pics, **asset_logos, **drive_file_pics,
                             **drive_file_logos, **onedrive_images,
                             **web_images, **web_logos, **attachment_logos, **gallery_logos},
                email_originals={**box_originals, **onedrive_originals},
                origin_sources={**{n: "box" for n in box_originals},
                                **{n: "onedrive" for n in onedrive_originals}},
                drive_images=(media_kit.get("images", []) if (media_kit and media_source == "drive") else []),
                drive_originals=(media_kit.get("originals", []) if (media_kit and media_source == "drive") else []),
                drive=creds.drive() if (media_kit and media_source == "drive"
                                        and (media_kit.get("images") or media_kit.get("originals"))) else None,
                budget=c.budget,
            )
            local_path = folder_path or ""
            stages["archive"] = {
                "status": "done",
                "detail": {
                    "localPath": local_path,
                    "folderName": (model.get("subject") or "")[:60],
                    "articleFile": (article_name or "article") + ".md",
                    "images": (uploaded or {}).get("images", 0),
                    "originals": (uploaded or {}).get("originals", 0),
                    "files": (uploaded or {}).get("files", []),
                },
            }
            print(f"[pipeline] archived local path={local_path} images={(uploaded or {}).get('images',0)}")
        except Exception as e:
            stages["archive"] = {"status": "error", "detail": {"error": str(e)}}
            print(f"[pipeline] archive failed: {e}")
    _emit(trace, "archive", stages["archive"]["status"], stages["archive"]["detail"])

    # T-058: the complete image inventory, now with archived paths where available.
    _inv = _save_asset_inventory(
        model, **c.inventory_kwargs(doc_images_detail=doc_images_detail,
                                    gallery_logos=gallery_logos,
                                    archive_dir=local_path),
        saved=(uploaded or {}).get("saved"),
        doc_images=(uploaded or {}).get("doc_images"),
        drive_saved=(uploaded or {}).get("drive_saved"),
        dry_run=dry_run)
    _files = _save_file_inventory(model, (uploaded or {}).get("originals_saved"),
                                  dry_run=dry_run)
    _prev_links = stages.get("assets", {}).get("detail", {}).get("links", 0)
    stages["assets"] = {"status": "done", "detail": {
        "links": _prev_links if isinstance(_prev_links, int) else 0,
        "images": len(_inv), "files": len(_files)}}
    _emit(trace, "assets", "done", stages["assets"]["detail"])

    # 7b) N-3/N-4 — capture the report/speech link and index the collected media so
    #     repurpose can find the image (incl. the gallery fallback) and the link.
    #     Capture-only for N-4: no fetch, no article/needs-human override.
    _report = _gov = None
    _inv = _inv if "_inv" in locals() else []
    try:
        from msme.receive import gov_summary, report_link
        if verdict.get("hasArticle"):
            _report = report_link.detect(
                subject=model.get("subject", ""),
                body=body_text,
                links=model.get("linksFound") or [],
                files=files,
            )
        _gov = gov_summary.capture(
            subject=model.get("subject", ""),
            body=body_text or model.get("bodyText", ""),
            links=model.get("linksFound") or [],
            files=files,
            from_email=model.get("fromEmail", ""),
        )
        stages["report"] = {
            "status": "done" if (_report or _gov) else "empty",
            "detail": {
                "reportUrl": (_report or {}).get("url", ""),
                "reportCandidates": (_report or {}).get("candidates", []),
                "speechUrl": (_gov or {}).get("url", ""),
                "media": len(_inv),
                "galleryMedia": sum(1 for m in _inv if m.get("source") == "gallery"),
            },
        }
    except Exception as e:  # noqa: BLE001 — capture must not fail the run
        _report = _gov = None
        stages["report"] = {"status": "error", "detail": {"error": str(e)[:300]}}
    _emit(trace, "report", stages["report"]["status"], stages["report"]["detail"])

    # 8) Build the 14-column checklist row (stored as strings for the sheet).
    row = {
        "subject": model["subject"],
        "threadId": model.get("threadId", ""),
        "messageId": model.get("messageId", ""),
        "rfc822MessageId": model.get("rfc822MessageId", ""),
        "date": model.get("date", "")[:10],
        "folderId": folder_id,
        "folderUrl": folder_url,
        "articleFile": (article_name or "article") + ".md",
        "hasArticle": "true" if verdict.get("hasArticle") else "false",
        # hasPic = deterministic: real photo image FILES present (email attachments
        # >= MIN_IMAGE_BYTES OR Drive media-kit photos). Images inside the
        # article PDF/DOCX are hasImageInArticle, not hasPic.
        "hasPic": "true" if has_pic else "false",
        # hasLogo = a standalone logo asset was provided: an attachment filename
        # contains "logo", OR an inline body logo, OR a direct asset-link logo.
        # hasUsableLogo is the N-1 option-B flag (>= 200 px or vector) and is
        # used by the ready/reply decision; it is not a 14-column checklist field.
        "hasLogo": "true" if has_logo else "false",
        "hasUsableLogo": "true" if has_usable_logo else "false",
        "hasLogoInArticle": "true" if verdict.get("hasLogoInArticle") else "false",
        "hasImageInArticle": "true" if verdict.get("hasImageInArticle") else "false",
        "subjectMatch": "true" if verdict.get("subjectMatch") else "false",
        "subjectScore": str(verdict.get("subjectScore", 0) or 0),
        "readyToFilter": "true" if verdict.get("readyToFilter") else "false",
        "emailType": ("report" if _report else
                      "government_summary" if _gov else "press_release"),
    }
    row["_runId"] = run_id
    if _report:
        row["_link"] = _report
    elif _gov:
        row["_link"] = _gov
    if needs_human:
        row["articleFile"] = ""
        row["_status"] = "needs_human"
        row["_needs_human_reason"] = needs_human_reason

    # 8b) Editorial filter — only for ready articles, inside the same pipeline.
    # The verdict is linked to the checklist row by checklist.save_checklist().
    if row["readyToFilter"] != "true":
        stages["filter"] = {"status": "skipped",
                            "detail": {"reason": "not ready to filter"}}
    elif dry_run:
        stages["filter"] = {"status": "skipped",
                            "detail": {"reason": "dry_run"}}
    elif not auto_filter:
        stages["filter"] = {"status": "skipped",
                            "detail": {"reason": "ENABLE_AUTO_FILTER=false"}}
    else:
        _farticle = {
            "subject": model.get("subject", ""),
            "from": model.get("from", ""),
            "date": model.get("date", ""),
            "bodyText": body_text,
        }
        try:
            _fresult = filter_judge.judge(_farticle)
            _fresult["input"] = {
                "subject": _farticle["subject"][:120],
                "from": _farticle["from"][:80],
                "date": _farticle["date"],
                "bodyTextLen": len(_farticle["bodyText"] or ""),
            }
            _ftext = (_farticle.get("bodyText") or "")[:12000]
            _fresult["article_text"] = _ftext
            _fresult["article_hash"] = hashlib.sha256(_ftext.encode("utf-8")).hexdigest()[:12]
            _fresult["article_len"] = len(_ftext)
            row["_filter"] = _fresult
            filter_log.log_verdict(_farticle, _fresult, source="receive")
            stages["filter"] = {
                "status": "done",
                "detail": {
                    "outcome": _fresult.get("outcome"),
                    "weighted": _fresult.get("weighted"),
                    "gate": _fresult.get("gate"),
                    "confidence": _fresult.get("confidence"),
                    "model": _fresult.get("model"),
                    "gates": _fresult.get("gates", {}),
                    "scores": _fresult.get("scores", {}),
                },
            }
        except Exception as e:
            _ferr = str(e)[:300]
            filter_log.log_error({**_farticle, "_source": "receive"}, e)
            row["_filter"] = {"outcome": "ERROR", "error": _ferr}
            stages["filter"] = {"status": "error", "detail": {"error": _ferr}}
    _emit(trace, "filter", stages["filter"]["status"], stages["filter"]["detail"])

    if not dry_run:
        db.save_pipeline_result(run_id, email_id, subject, stages, row)

    # 9) If the article is NOT ready to filter, email the sender an apology that
    #    explains why + what's missing + how to resend. For development this goes
    #    to config.REPLY_TO_EMAIL (fixed_email mode); later REPLY_MODE="sender"
    #    switches to the email's real From address.
    if row["readyToFilter"] == "false":
        if dry_run:
            stages["reply"] = {"status": "skipped", "detail": {"reason": "dry_run"}}
            _emit(trace, "reply", "skipped", stages["reply"]["detail"])
        else:
            try:
                from msme.receive import reply
                result = reply.send_reply_for_row(
                    service, model, row,
                    thread_id=model.get("threadId"),
                    msg_id=model.get("messageId"),
                )
                if result.get("skipped"):
                    print(f"[pipeline] reply skipped: {result['skipped']}")
                else:
                    print(f"[pipeline] rejection reply sent to {result.get('sent_to')} (id={result.get('id')})")
                    row["replySent"] = "true"
            except Exception as e:
                print(f"[pipeline] reply failed for {email_id}: {e}")
                row["replySent"] = "error"

    if not dry_run:
        db.log_run_end(
            run_id,
            "needs_human" if needs_human else "success",
            error=needs_human_reason if needs_human else "",
            model=tokens.get("model", ""),
        )
    return row

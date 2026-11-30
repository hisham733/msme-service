# S22 · D56 — every stored image is in `email_media`

**Built:** 2026-11-28 · **Proof:** **353 tests OK** (8 skipped), `compileall` clean, Docker rebuilt,
`/health` ok, live reconciliation + one live email.

## 1. The rule

For every email: **every image file in `all_emails/<subject>/images/` has an `email_media` row, and
every row points to a real file.** One row per occurrence; the same bytes may be one file shared by
several rows. No `size=0` rows, no trackers/signatures/1×1.

## 2. How it is enforced

- `archive_email` writes each image once (sha1 dedupe) and returns `saved {name → path,size,sha1}`,
  plus `doc_images` and `drive_saved`.
- `asset_collect.build_all(saved=…)` keeps only rows whose file was saved and writes the exact
  path/size/sha1 (no name guessing; the empty-stem glob bug is gone).
- Extracts **all** images: body `<img>` (configurable `MAX_BODY_IMAGES`), inline `cid:`, every image in
  attached/Drive/OneDrive/Box PDFs/DOCX (not only photos), Drive kit images, web, asset, OneDrive,
  Box, gallery.
- **Media `picked` retired.** `save_email_media`/`media_index` are no longer called; media rows use
  `scope='all'`. Repurpose copies the archive `images/` folder. **Link `picked` stays** (chosen
  report/speech).
- **Budget:** configurable source caps + `MAX_MEDIA_BYTES_PER_EMAIL` 300 MB and
  `MAX_MEDIA_SECONDS_PER_EMAIL` 180 s; the trace records `mediaBudget.stopped`.
- `tools/reconcile_email_media.py` fixed existing folders; it skips duplicate `_N` versions and keeps
  the richest.

## 3. Live proof

| Check | Result |
|---|---|
| Reconciliation | 186 messages, **738 files** indexed, 86 duplicate version folders skipped |
| `email_media` | **758 rows / 739 distinct paths** (739 files), **0** rows with a missing file, **0** `size=0`, **0** media `picked` |
| New live run (checklist 445, ELRIDGE) | 2 doc-image rows over **1** deduped file; both point to the real file; 0 picked; repurpose copied that file |
| Row 440 (Listicle) | `mediaCount` now **6** (3 body + 3 Drive), previously picked 3 |

## 4. Decisions locked

| # | Choice |
|---|---|
| 1 | junk out |
| 2 | metadata-only rows deleted |
| 3 | **C** — configurable caps + 300 MB/180 s budget |
| 4 | **B** — one row per occurrence (sha1-deduped file) |
| 5 | media `picked` removed; link `picked` kept |
| 6 | reconciliation tool run |

Docs updated: `DATABASE.md`, `DATABASE-COLUMNS.md`, `RECEIVE-STAGE.md`, `D56`, `NOW.md`.

## What I recommend next

**New session, low effort:** the remaining known gap is **P1** — plain-text `email`/`phone` link rows
still have no `place_*`. Commit/push this work when you are ready (not committed yet).

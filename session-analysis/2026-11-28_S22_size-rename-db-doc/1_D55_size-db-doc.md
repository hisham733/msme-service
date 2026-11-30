# S22 · `email_media.bytes` → `size`, plus a column/value dictionary

**Built:** 2026-11-28 · **Proof:** `python3 -m unittest discover -s tests -p 'test_*.py'` → **348 OK**
(8 skipped), `compileall` clean, Docker rebuilt, `/health` ok, live DB migrated.

## 1. The rename (D55)

- `email_media.bytes` → **`size`**; `bytes` is removed.
- `init_db()` migrates an old DB with
  `ALTER TABLE email_media RENAME COLUMN bytes TO size` (SQLite 3.46.1 supports it).
- Fresh CREATE and both writers (`save_email_media`, `save_email_image_index`) use `size`.
- Producers emit `size`: `media_index.build_rows`, `normalize.collect_images`,
  `asset_collect._row`/`merge`/`apply_archive_paths`.
- Raw-data `bytes` keys (`web_fetch`, `drive_fetch`, `box_fetch`, `gallery`, repurpose engine) are
  unchanged — they are the bytes themselves, not the DB size field.
- `/api/editor/images` now returns `size`; no in-repo consumer read `bytes`.

Live check: 194 rows, `size` present, `bytes` gone, `sum(size)=271,509,683` (identical to the old
`sum(bytes)`), 152 non-zero. Pre-rename copy: `/tmp/opencode/msme-before-size-rename.sqlite3`.

⭐ Decision — §1 ✅ nothing to decide (user asked to remove `bytes`).

## 2. New column dictionary

`docs/workflow/DATABASE-COLUMNS.md` explains the core tables and every column, with value
dictionaries and examples — including:

- `email_media.source`: `email_attachment`, `attachment`, `html_img`, `body`, `doc_embed`, `drive`,
  `onedrive`, `box`, `web`, `asset_link`, `gallery`
- `email_media` placement: `place_zone`, `place_align`, `place_container`, `place_section`,
  `place_near_text`, `place_confidence`, `place_index/total/ratio`
- `email_links`: `link_type`, `source`, `role`, `scope`, the `is_*` flags and the same `place_*`
- `checklist`, `emails`, `runs`, `pipeline_results`, `filter_results`, publish and timeline tables
- annotated example rows and copy-paste queries

Added to `docs/INDEX.md`; `DATABASE.md` and the schema diagram now show `size`.

⭐ Decision — §2 ✅ nothing to decide.

## 3. Verification

| Check | Result |
|---|---|
| Full tests | **348 OK** (3 new: size key, size write, legacy `bytes` migration) |
| `compileall` | clean |
| Docker | rebuilt, healthy |
| Live DB | `size` present, `bytes` absent, sum preserved |
| Diagram | `database-schema.dot/svg/png` regenerated with `size` |

⭐ Decision — §3 ✅ nothing to decide.

## Recap

| Item | State |
|---|---|
| `email_media.bytes` → `size` | done, live |
| Producer keys → `size` | done |
| Raw byte keys untouched | verified |
| Column/value dictionary | `docs/workflow/DATABASE-COLUMNS.md` |
| Registers | `D55`, `NOW.md`, indexes rebuilt |

## What I recommend next

**New session** (thinking effort low) if you want the earlier open work: **P1** (plain email/phone
link rows have no `place_*`) and **P2** (inline `cid:` images in `picked`/archive). Commit/push this
rename when you are ready — it is not committed yet.

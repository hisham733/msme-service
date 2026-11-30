# S22 · D58 — `email_media` → `email_image` + expanded column reference

**Built:** 2026-11-28 · **Proof:** **354 tests OK** (8 skipped), `compileall` clean, Docker rebuilt,
`/health` ok, live migration verified, reconcile dry-run reports 0 changes.

## 1. Table rename (D58)

- Live table renamed with `ALTER TABLE email_media RENAME TO email_image`; data preserved:
  **758 rows / 739 distinct paths**.
- Old indexes dropped; new ones: `idx_email_image_msg`, `idx_email_image_msg_scope`,
  `idx_email_image_source`.
- All SQL in `msme/db.py`, `tools/reconcile_email_media.py`, dashboard/API and the diagram tool now uses
  `email_image`.
- **Function names kept for back-compat:** `db.list_email_media`, `db.save_email_media`,
  `db.save_email_image_index` all read/write `email_image`. Tool filename `reconcile_email_media.py`
  also kept. `email_links` is unchanged (its `role` is a link role, not this column).

⭐ Decision — §1 ✅ nothing to decide.

## 2. Expanded reference doc

`docs/workflow/EMAIL-IMAGE.md` (replaces `EMAIL-MEDIA.md`) now explains **every column** and **every
kind of data that can go in it**:

- `source`: `body`, `html_img` (inline cid), `attachment`, `email_attachment`, `doc_embed`, `drive`,
  `onedrive`, `box`, `web`, `asset_link`, `gallery`, `archive` — with example name/src/container.
- `selection_role` (`candidate`/`logo`/`featured`), `kind`, `scope`, `usable`, `chosen`, `mime`,
  `reason`, `place_zone`, `place_align`, `place_container`, `place_confidence`.
- “What data actually goes in” table by situation, same-bytes/sha1 example, who uses the table, and
  copy-paste queries.

⭐ Decision — §2 ✅ nothing to decide.

## 3. Proof

| Check | Result |
|---|---|
| Migration test | old `email_media` + old columns → `email_image` with the final columns, value kept |
| Full suite | **354 OK** |
| Live tables | `emails`, `email_links`, `email_image` (no `email_media`) |
| Indexes | `idx_email_image_*` |
| Rows | 758 / 739 distinct, unchanged |
| Reconcile dry-run | `inserted 0`, `deleted 0` → invariant already holds |
| Diagram | regenerated with `email_image` |

## What I recommend next

Nothing blocking. P1 (plain `email`/`phone` link rows have no `place_*`) is still open. Commit/push
when you are ready — this work is not committed yet.

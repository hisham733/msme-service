# S22 · D60 — `email_file` for archived originals

**Built:** 2026-11-28 · **Proof:** **360 tests OK** (8 skipped), `compileall` clean, Docker rebuilt,
`/health` ok, live run checklist **446**.

## 1. What was built

- New table **`email_file`**: `id, message_id, checklist_id, name, mime, size, sha1, path, kind,
  source, created_at` + `idx_email_file_msg/source`.
- `archive_email` now returns **`originals_saved`** as a *list* (same-name originals keep two entries
  and two paths); `saved` (images) is unchanged. The article `.md` is excluded.
- Granular `source`: `attachment`, `drive`, `onedrive`, `box`, `google_doc`, `linked`.
- `pipeline._save_file_inventory` → `db.save_email_file_index`; `checklist_id` filled by
  `attach_assets_to_checklist`.
- `db.list_email_files(message_id)` is the only reader. **No API/UI** (by decision).
- **No backfill:** old `originals/` files stay unindexed; new runs populate.

⭐ Decision — §1 ✅ nothing to decide.

## 2. Live proof (checklist 446, MRCA press release)

| name | kind | source | size | mime |
|---|---|---|---|---|
| `BM_AA_271126.docx` | docx | attachment | 24,592 | `application/vnd...wordprocessingml.document` |
| `CN_AA_271126.docx` | docx | attachment | 25,221 | same |
| `EN_AA_271126.docx` | docx | attachment | 24,670 | same |
| `Photo Caption.docx` | docx | attachment | 360,300 | same |

- 4 rows, `checklist_id=446`, real paths in `originals/`, sha1 present.
- Same run also confirmed **P1**: plain email/phone rows have `place_zone`/`place_align='flow'`.

⭐ Decision — §2 ✅ nothing to decide.

## 3. Docs

- `docs/workflow/EMAIL-FILES.md` — columns, `kind`/`source` dictionaries, examples, who writes/reads,
  no-backfill rule, queries.
- `DATABASE.md` (23 tables, schema + `D60`), `DATABASE-COLUMNS.md`, `INDEX.md`, `NOW.md`, `D60.md`.
- Schema diagram regenerated with `email_file`.

⭐ Decision — §3 ✅ nothing to decide.

## 4. Proof

| Check | Result |
|---|---|
| Full suite | **360 OK** |
| Live table | `email_file` + indexes |
| New run | 4 DOCX → 4 rows, source `attachment`, checklist_id 446 |
| Old originals | not indexed (no backfill, by decision) |
| Diagram | 23 tables |

## What I recommend next

Nothing blocking. Commit/push when ready — not committed yet.

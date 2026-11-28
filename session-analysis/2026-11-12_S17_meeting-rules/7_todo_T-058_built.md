# T-058 built — full link/image inventory

*Reply 2026-11-12 (S17), message 7.*

## 1. What was built

The complete per-email inventory now lives in the **existing** `email_links` and `email_media`
tables, separated by `scope='picked' | 'all'`.

| Area | Change |
|---|---|
| `msme/db.py` | inventory columns + indexes; `save_email_link_index`, `save_email_image_index`, `attach_assets_to_checklist`; all existing reads filtered to `picked` |
| `msme/receive/normalize.py` | `bodyHtml`, `inlineImages`, `cidMap`, `linkResolutions`; `collect_links()` and `collect_images()` |
| `msme/receive/gmail.py` | per-part `Content-ID`/disposition and inline-image map |
| `msme/receive/asset_collect.py` | new: row builders, merge, archive-path fill |
| `msme/receive/pipeline.py` | links saved right after normalize; images saved on library-update, ai_error and after archive (including needs_human) |
| `msme/receive/checklist.py` | attaches `checklist_id` to the inventory rows |
| `drive_fetch` / `onedrive_fetch` / `box_fetch` / `web_fetch` | `imagesAll` full metadata beside the capped download list |
| `msme/receive/dashboard.py` | `GET /api/editor/links`, `GET /api/editor/images`; tracker tokens masked |
| `msme/config.py` | `MAX_ALL_LINKS=1000`, `MAX_ALL_IMAGES=500`, `COLLECT_ALL_ASSETS` |
| tests + docs | `tests/test_asset_collect.py` (12 tests); receive and database docs updated |

Links captured: http, mailto, tel, plain email, plain phone, anchor; roles and flags
(tracker/social/unsubscribe/asset/resolved). Images captured: HTML/`srcset`/CSS, `cid:`,
`data:`, attachments, doc embeds, Drive/OneDrive/Box/web `imagesAll`, gallery; dimensions,
`dims_source`, `kind`, `usable`, `reason`, flags.
⭐ Decision — §1: nothing to decide; the four design choices are as you answered.

## 2. Verification (run, not claimed)

- `python3 -m compileall -q msme run.py tools tests` → clean.
- `python3 -m unittest discover -s tests -p 'test_*.py'` → **309 tests OK (8 skipped)**,
  including the 12 new T-058 tests and the existing media/export regressions.
- Migration on a **copy of the live DB**: new columns added; old rows read as `picked`
  (`email_links` 1 picked, `email_media` 6 picked) — no visible change.
- `/api/editor/links` and `/api/editor/images` are registered in the app route table.
- `ruff` is not installed in the system Python, so the lint step was not run.
⭐ Decision — §2: nothing to decide.

## 3. What remains

- **One live email run** and then read both tables with `sqlite3 -readonly` (the todo stays
  `open` until that proof). The inventory writes only on a non-dry run.
- No UI page by your decision; the two APIs are the read path.
- Old emails cannot be backfilled (raw HTML is not stored); the inventory starts with new runs.

## Recap

| Item | State |
|---|---|
| Schema + scope separation | done |
| Collectors (links/images) | done |
| Pipeline save points (incl. early exits) | done |
| APIs | done |
| Tests | 12 new; suite 309 OK |
| Live email proof | pending |

## What I recommend next

Run one real email (Checklist → Run), then:

```sql
select link_type, role, is_tracker, raw_url from email_links where scope='all' order by id desc limit 20;
select source, kind, width, height, usable, reason from email_media where scope='all' order by id desc limit 20;
```

If those look right, mark T-058 closed and commit with `T-058` in the message. Same session,
medium thinking.

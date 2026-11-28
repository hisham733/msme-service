# System workflow docs → `docs/the new workflow after meeting 11-Nov/`

*Reply 2026-11-12 (S17), message 3.*

## 1. Where the docs now live

| Path | Content |
|---|---|
| `docs/the new workflow after meeting 11-Nov/system workflow/README.md` | the whole chain, runtime wiring, statuses, invariants |
| `.../01-receive.md` | Gmail → normalize → decide → fetch → select → extract → logo scan → library update/gallery → verify → archive → row → filter → reply |
| `.../02-filter.md` | 3 critical gates, 11 weighted scores, code routing, ambiguity, rubric versioning |
| `.../03-repurpose.md` | export → inbox → draft → image select → 23 checks → retry/HOLD → build |
| `.../04-rules-and-guardrails.md` | agent rules + the engine's two `SKILL.md` AI rules |
| `.../05-database.md` | **new**: every table, column, index, migration, join, status and safe-read command |

The five earlier stage docs now sit in this folder; the root `system workflow/` copy is gone.
`docs/INDEX.md` gained one row so the folder is on the docs map.
⭐ Decision — §1: nothing to decide.

## 2. The database doc — what it answers exactly

- **Ground rules:** one `data/msme.sqlite3`, schema created by `msme/db.py:init_db()` (`:59`),
  no declared foreign keys, `busy_timeout=5000`, JSON-in-TEXT columns.
- **Write path per email:** webhook → `runs` → `emails` → `pipeline_results` → `checklist` →
  `email_links`/`email_media` → `filter_results` → `runs` end; then export → `repurpose_exports`,
  engine → `repurpose_runs`/`repurpose_events`, P0-1 → `stage_runs`/`article_events`/
  `validation_results`/`images`.
- **Exact schema** for all 22 tables plus every index and every startup migration.
- **Joins:** a table of every logical key, an ER diagram, and the note that `checklist` has no
  `run_id` (found through `messageId` → `runs.email_id`).
- **Checklist contract:** the 14 columns in order, plus the extras (`replySent`, `messageId`,
  `rfc822MessageId`, `emailType`, `article_hash`) and the flag string convention.
- **Acceptance query:** `db.article_timeline(checklist.id)` joins receive → filter → repurpose →
  validation → events.
- **Gotchas:** append-only `filter_results`, one-row `gmail_watch`, UNIQUE `repurpose_runs.folder`,
  WAL/backup rule, never commit `data/`.

⭐ Decision — §2: nothing to decide.

## 3. Verified against the live file

Read-only check of `data/msme.sqlite3`:

- `.tables` returned **22 tables**, matching the doc's catalog one for one.
- Live counts at the check: `checklist` **253**, `filter_results` **32**,
  `repurpose_exports` **21**, `validation_results` **407**.

These counts are a spot-check, not a snapshot to quote later; the dashboard is the live source.
⭐ Decision — §3: nothing to decide.

## 4. Changes and verification

- Markdown only: no `.py`, test, register or config file changed.
- No register edit, so `build_register_indexes.py` was not needed.
- `docs/INDEX.md` updated (one row).

| Item | State |
|---|---|
| Docs folder at the requested path | ✅ |
| One md per process (receive/filter/repurpose) | ✅ |
| Rules md | ✅ |
| Database md | ✅ |
| Live table list matches | ✅ 22/22 |

## What I recommend next

Add a `06-operations.md` (what to run, what to check, and the one-page recovery for HOLD/needs_human)
so the folder is usable without opening the code. Small follow-up in this session; no compaction
needed.

# One database document — `docs/workflow/DATABASE.md`

*Reply 2026-11-22 (S19), message 3. Docs only; no code changed.*

## 1. What was written

**`docs/workflow/DATABASE.md`** — 668 lines, 3 Mermaid diagrams, written against the live file and
`msme/db.py:init_db()` **verified this session** (2026-11-22), not copied from the old pages.

| Section | What it gives you |
|---|---|
| Ground rules | one SQLite file, schema = code, no foreign keys, WAL, JSON-in-TEXT |
| Write path | sequence diagram: webhook → `runs` → `emails` → inventory → trace → checklist → filter → repurpose |
| Table catalogue | all **22 tables**, grouped by stage, each with **live row counts**, writer and reader |
| Checklist contract | the 14 columns + extras, `emailType`, `hasUsableLogo`, re-run behaviour |
| Joins | ER diagram + a key-by-key table; the fact that `checklist` has **no `run_id`** |
| Article timeline | `article_id = checklist.id` (`D46`), `db.article_timeline()` |
| Two scopes | `picked` vs `all` for `email_links` / `email_media` (`T-058`), with a diagram |
| Statuses | every vocabulary with the counts seen in this file |
| Which table answers what | 10 common questions → the table to read |
| Runs safely | `sqlite3 -readonly`, `.backup`, what never to delete |
| Not in the DB | archive folders, settings JSON, JSONL logs, `run.json`, secrets |
| Gotchas | 10, including the two places that define the 14 columns |
| Changing it | the 6-step schema-change procedure (incl. the MySQL twin + tests) |
| Schema | full live dump of `CREATE TABLE` / `CREATE INDEX` |

The three diagrams are the write-path sequence, the ER model, and the two-scope split.

⭐ Decision — §1: nothing to decide; this is the document you asked for.

## 2. What was archived

Moved **unchanged** to `delet/old-docs/database/` (same pattern as the receive archive, `D49`):

- `DATABASE-FLOW.md` — database flow/table map measured 2026-11-06, before T-058.
- `05-database.md` — the post-11-Nov database reference (2026-11-12).
- `database-schema.dot` / `.svg` / `.png` — the 2026-11-11 graph; it predates the `scope` columns, so
  it no longer matched the file. That staleness is why it went with the docs rather than staying live.

**Kept:** `docs/reference/future-mysql/schema_mysql.sql` (the MySQL twin every schema change must
update), `ARCHITECTURE.md`, `CODE-MAP.md`, `N-*` rule specs, meetings and operations.

`docs/` now has **exactly one** database document: `docs/workflow/DATABASE.md`.

⭐ Decision — §2: nothing to decide.

## 3. Verification

- **Schema diff:** every one of the 22 live tables appears in the doc's schema block; no live table is
  missing.
- **Counts:** all 22 catalogue row counts match `select count(*)` on the live file (253 checklist, 368
  runs, 263 pipeline results, 407 validations, 0 stage runs, …).
- **Contract:** the 14-column string in the doc matches `msme.db._COLUMNS` exactly; `COLUMNS` in
  `checklist.py` is the second copy and is called out as a gotcha.
- **Functions named:** `init_db`, `article_timeline`, `cost_receive_rows`, `cost_filter_rows`,
  `cost_repurpose_rows` all exist.
- **Links:** `docs/INDEX.md` and the system-workflow README point at `workflow/DATABASE.md`, and the
  relative link resolves to a real file.
- **Registers:** `decisions/D50.md` recorded; `build_register_indexes.py` → **49 decisions**, 59 todo
  (7 open). `T-056` and `T-058` paths updated; the `D49` sentence about `DATABASE-FLOW.md` is marked
  superseded by `D50`.
- No code, test, page or prompt referenced the moved files.

⭐ Decision — §3: nothing to decide.

## 4. One choice left

The archive is kept, like the receive one. Because the two markdown files were git-tracked and `delet/`
is gitignored, the next commit will show them as deleted from the repository.

- **A — keep the archive (recommended):** readable here, recoverable from git history; the live tree
  already has one database doc.
- **B — delete permanently:** `rm -rf delet/old-docs/database/`. The graph files and `05-database.md`
  are untracked, so they would be gone for good.

⭐ Decision — §4: A or B? Not blocking.

## Recap

| Item | State |
|---|---|
| `docs/workflow/DATABASE.md` | created — 668 lines, 3 diagrams, 22 tables, live counts |
| 5 files (2 md + 3 graph files) | archived in `delet/old-docs/database/` |
| `docs/INDEX.md` · system-workflow README · T-056 · T-058 · D49 | updated |
| `decisions/D50.md` | recorded; indexes rebuilt (49 decisions) |
| Code / tests | untouched |

## What I recommend next

Read §2 and §6 of the new page first — the catalogue tells you *where* a fact lives, and the scope
section explains why `email_links` looks almost empty (1 row): only emails processed after T-058 write
the full inventory. Then pick §4 A or B. Thinking effort: none.

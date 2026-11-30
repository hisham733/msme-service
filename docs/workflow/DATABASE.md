# The database — `data/msme.sqlite3`

*The single database reference for the project (`D50`). One SQLite file holds every stage's state:
receive, filter, repurpose, the article timeline, auth and the webhook queue. This page explains what
is written, when, by which code, and how the tables join. Schema and row counts verified against the
live file on **2026-11-26** (`sqlite3 -readonly`); the schema itself is created by
`msme/db.py:init_db()`.*

> Older database pages (`DATABASE-FLOW.md`, `05-database.md`) and the 2026-11-11 schema graph were
> moved unchanged to `delet/old-docs/database/` on 2026-11-22. Use this page.

---

## 0. Ground rules

- **One file:** `data/msme.sqlite3`. Docker mounts `./data:/app/data`, so container and host read the
  same file. There is no second database and no MySQL/Postgres in use.
- **Schema = code.** Tables are created and migrated by `msme/db.py:init_db()` at startup. There is no
  migration tool. A schema change is an `init_db()` edit plus a test (`D46`).
- **No declared foreign keys.** Every relationship is an ID held in code; nothing is enforced by SQL.
- **Concurrency:** `_connect()` sets `PRAGMA busy_timeout = 5000`. WAL files (`-wal`, `-shm`) are part of
  SQLite; never delete them while the app is running.
- **JSON lives in TEXT columns** — always `json.loads`/`json.dumps`; never query inside them with SQL.
- **The DB is data:** never commit `data/`. The prepared MySQL twin
  (`docs/reference/future-mysql/schema_mysql.sql`) is updated with the same change, per the `db.py`
  header.

## 1. Write path of one email

```mermaid
sequenceDiagram
    participant W as webhook / scheduler
    participant P as receive pipeline
    participant DB as data/msme.sqlite3
    participant F as Jev (filter)
    participant X as repurpose export

    W->>DB: webhook_events + webhook_messages (queue, deduped)
    P->>DB: runs (log_run_start)
    P->>DB: save_email (envelope, early)
    P->>DB: save_email_link_index (scope='all', parse-only)
    P->>DB: pipeline_results (stage trace + row JSON)
    P->>DB: save_email_image_index (scope='all')
    P->>DB: checklist (save_checklist, from dashboard/queue)
    DB->>DB: attach_assets_to_checklist (fills checklist_id)
    DB->>DB: email_links / email_image (scope='picked')
    alt row is readyToFilter
        P->>F: judge(article)
        DB->>DB: filter_results (linked to checklist_id)
    end
    P->>DB: runs (log_run_end: success | needs_human | ai_error)
    X->>DB: repurpose_exports (on ACCEPT)
    X->>DB: repurpose_runs + repurpose_events (mirror of run.json)
    Note over DB: D46 mirror: stage_runs, article_events, validation_results, images
```

Two distinctions that matter:

- **`runs`** is *one attempt* (status and error).
- **`pipeline_results`** is *what happened inside it* (the stage trace). A run can end
  `needs_human` while its pipeline result is still `success`, because the stages did run.

## 2. Table catalogue

23 tables. Row counts are from the live file on 2026-11-28 and are only a snapshot — they show which
tables are hot and which are sparse.

### 2.1 Receive

| Table | Rows | One row is | Written by | Read by |
|---|---:|---|---|---|
| `runs` | 375 | one receive attempt | `db.log_run_start` / `log_run_end` | `/logs.html`, editor |
| `emails` | 14 | one received email envelope (no body) | `db.save_email` | AI Model page, joins |
| `pipeline_results` | 270 | the stage trace + row JSON for one run | `db.save_pipeline_result` | `/flow.html`, Workflow Lab, editor, cost |
| `checklist` | 260 | one processed email: 14 contract columns + extras | `db.save_checklist` | `/checklist.json`, editor, filter history, export |
| `email_links` | 96 | one link for an email (report/speech/source + full inventory) | `db.save_email_link` / `save_email_link_index` | export (`meta.json`), editor, `/api/editor/links` |
| `email_image` | 758 | one stored image occurrence (`path`/`size`/`sha1`) | `db.save_email_image_index` (from the archive manifest) | repurpose (copies the folder), editor, `/api/editor/images` |
| `email_file` | 0 | one archived non-image original (PDF/DOCX/TXT/MD) | `db.save_email_file_index` (from the archive manifest) | DB-only (`db.list_email_files`); new runs only (`D60`) |
| `webhook_events` | 36 | one Pub/Sub event (dedupe) | `webhook_gmail` | webhook receiver |
| `webhook_messages` | 13 | one Gmail id queued for processing | `webhook_gmail` / queue | receive queue |
| `gmail_watch` | 1 | the single Pub/Sub watch | webhook / scheduler | watch renewal |

**Sparse by design:** `emails` (14 rows) is not a full mirror; `email_links` / `email_image`
(96 / 46 rows) are only written for emails processed after T-058. Empty does
not mean broken.

### 2.2 Filter

| Table | Rows | One row is | Written by | Read by |
|---|---:|---|---|---|
| `filter_results` | 35 | one verdict for one checklist row/run | `db.save_filter_result` (receive + re-runs) | filter history, editor, export, cost |
| `filter_config_versions` | 2 | one rubric save/restore snapshot | filter service | config history, restore |

### 2.3 Repurpose

| Table | Rows | One row is | Written by | Read by |
|---|---:|---|---|---|
| `repurpose_exports` | 22 | one accepted article exported to the inbox | `repurpose_export` | runner, `/repurpose.html` |
| `repurpose_runs` | 21 | the latest engine run per folder (mirror of `run.json`) | `runner` | `/repurpose.html`, cost |
| `repurpose_events` | 29 | an append-only engine event per folder | `runner` | `/repurpose.html` |

### 2.4 Article-keyed timeline (`D46`)

| Table | Rows | One row is | Written by |
|---|---:|---|---|
| `stage_runs` | 0 | one stage execution (`run_id` PK) | `db.add_stage_run` |
| `article_events` | 20 | an append-only dashboard event | `db.add_article_event` |
| `validation_results` | 407 | one validator rule result | `db.add_validation_results` |
| `images` | 19 | one image-selection provenance decision | `db.add_image` |

These four are keyed by **`article_id` = `checklist.id`**. Today they are filled by
`tools/backfill_repurpose.py`; `stage_runs` is still empty because the live runner does not call
`add_stage_run` yet — a known gap, not a schema problem.

### 2.5 Security / auth

| Table | Rows | One row is | Written by |
|---|---:|---|---|
| `users` | 3 | admin/editor account (scrypt hash) | auth, `/users.html` |
| `sessions` | 1 | one login session (hashed token + CSRF) | auth |
| `login_attempts` | 0 | one login try (lockout counter) | auth |
| `audit_log` | 83 | one who-changed-what record | auth, filter service |

`sessions` / `login_attempts` are 0 because expired sessions are cleared and no failed login has been
recorded since the file was last reset — not because auth is unused.

## 3. The checklist contract

`msme/db.py:41` defines the **14 columns**; their order is the contract with CSV and every report:

```text
subject, threadId, date, folderId, folderUrl, articleFile,
hasArticle, hasPic, hasLogo, hasLogoInArticle, hasImageInArticle,
subjectMatch, subjectScore, readyToFilter
```

Everything else is an **extra column**, not part of the 14-column contract:

| Extra column | Purpose |
|---|---|
| `id` | the article key (`article_id` for the whole timeline, `D46`) |
| `created_at` | row insert time |
| `replySent` · `replyTo` · `replyAt` | whether/when the "what is missing" reply was sent |
| `messageId` | Gmail API message id (joins + email link) |
| `rfc822MessageId` | the email's own `Message-ID` header |
| `emailType` | `press_release` · `report` · `government_summary` · `library_update` |
| `article_hash` | duplicate detection + timeline join to `filter_results` |

Rules:

- Flags are the strings **`"true"` / `"false"`**; `subjectScore` is a string integer.
- `hasUsableLogo` is **not** a column — it lives in the row JSON and in `email_image`; it controls the
  reply and the gallery.
- `emailType` was added late: **246 of 260** rows are empty. Empty means "not set", not "unknown".
- A re-run inserts a **new** checklist row (same `messageId`, new `id`), so history is preserved and the
  latest `id` is current. `checklist` has no `run_id`; the run is found through `messageId` → `runs.email_id`.

## 4. How the tables join

There are **no foreign keys**; all links are code-held IDs.

```mermaid
erDiagram
  runs ||--|| pipeline_results : run_id
  runs ||--o{ filter_results : run_id
  checklist ||--o{ filter_results : checklist_id
  emails ||--o| checklist : message_id
  emails ||--o{ email_links : message_id
  emails ||--o{ email_image : message_id
  checklist ||--o{ stage_runs : article_id
  checklist ||--o{ article_events : article_id
  checklist ||--o{ validation_results : article_id
  checklist ||--o{ images : article_id
  checklist ||--o| repurpose_exports : checklist_id
  repurpose_exports ||--o| repurpose_runs : folder
  webhook_events ||--o{ webhook_messages : event_id
  users ||--o{ sessions : user_id
  users ||--o{ audit_log : actor_id
  users ||--o{ filter_config_versions : actor_id
```

| From | To | Key | Meaning |
|---|---|---|---|
| `emails.message_id` | `checklist.messageId` | 1:1 | email envelope for a processed row |
| `emails.message_id` | `runs.email_id` | 1:1 | the run that processed it |
| `pipeline_results.run_id` | `runs.id` | 1:1 | one stage trace per run |
| `filter_results.checklist_id` | `checklist.id` | N:1 | latest `id` = current verdict |
| `filter_results.run_id` | `runs.id` | N:1 | run that produced the verdict |
| `email_links.message_id` | `emails.message_id` | N:1 | links per email (both scopes) |
| `email_image.message_id` | `emails.message_id` | N:1 | stored images per email |
| `webhook_messages.event_id` | `webhook_events.event_id` | N:1 | one event → many messages |
| `webhook_messages.message_id` | `runs.email_id` | logical | the queue id is the Gmail id |
| `repurpose_exports.checklist_id` | `checklist.id` | 1:1 | one export per accepted article |
| `repurpose_runs.folder` | `repurpose_exports.folder` | logical | engine state for an export |
| `stage_runs.article_id` | `checklist.id` | N:1 | stage timeline |
| `article_events.article_id` | `checklist.id` | N:1 | event timeline |
| `validation_results.article_id` | `checklist.id` | N:1 | per-rule results |
| `images.article_id` | `checklist.id` | N:1 | image provenance |
| `sessions.user_id` | `users.id` | N:1 | one session per user |
| `audit_log.actor_id` | `users.id` | N:1 (nullable) | who did it |
| `filter_config_versions.restored_from` | `filter_config_versions.id` | self | restore chain |
| `filter_results.config_hash` | `filter_config_versions.config_hash` | logical | rubric used |

### 4.1 The full column map

Every table, every column, its type and its joins — generated from this live file on 2026-11-26:

![Every table, every column and every link](database-schema.svg)

Full size: [SVG](database-schema.svg) · [PNG](database-schema.png) · source:
[DOT](database-schema.dot).

**How to read it:** blue header = the table; **PK** = primary key; a solid edge is an id held in code;
a dashed edge is a logical join (this SQLite file declares no foreign keys). Tables are grouped by the
stage that owns them: Receive · Filter · Repurpose · Article timeline · Security/auth.

The picture is generated, never hand-edited:

```bash
python3 tools/build_database_diagram.py
# reads data/msme.sqlite3 read-only -> database-schema.dot/svg/png
```

## 5. The article-keyed timeline (`D46`)

The canonical key is **`checklist.id`** (`article_id`), never a folder name. One Python helper joins the
whole chain; it is not a SQL view:

```python
from msme import db
db.article_timeline(423)   # 423 = checklist.id
# -> receive stage_runs -> filter verdict(s) -> repurpose run(s) -> validation -> events
```

`tools/backfill_repurpose.py --apply` rebuilds the article-keyed mirror
(`repurpose_exports/runs/events`, `validation_results`, `images`) from `data/repurpose_export.json`
and each `repurpose_inbox/<folder>/run.json`. It is idempotent and dry-run by default.

## 6. `scope` — links two shelves, media one stored set (`T-058`, `D56`)

`email_links` still has two shelves; `email_image` now has **one stored set**:

| `scope` | Meaning | Written by | Read by |
|---|---|---|---|
| `email_links.picked` | the chosen report/speech/source link | `save_email_link` | `primary_links`, `repurpose_export` (`meta.json`) |
| `email_links.all` | every link occurrence (trackers, social, unsubscribe, mailto/tel/email/phone) | `save_email_link_index` | `/api/editor/links` |
| `email_image.all` | **one row per stored image occurrence**; `path`/`size`/`sha1` always point at a real file | `save_email_image_index` (from the archive manifest) | `/api/editor/images`, repurpose (counts) |

**D56 invariant.** For every email: *every image file in `all_emails/<subject>/images/` has at least
one `email_image` row, and every row points to a real file in that folder.* There is no media
`picked` shelf any more: `save_email_media` / `media_index` are retired, and repurpose copies the
archive `images/` folder instead of a curated list. Rows with `size=0` (metadata-only) are removed.

- One row per **occurrence**; the same bytes may be one file shared by several rows (same `path`),
  e.g. an image both attached and embedded in the body.
- Trackers, signatures and 1×1 pixels are kept out of `images/` and `email_image`.
- `tools/reconcile_email_media.py` walks existing folders and indexes/repairs old rows
  (`--apply` to write). It skips duplicate `_N` version folders and keeps the richest one.
- Source caps are configurable (`MAX_BODY_IMAGES`, `MAX_DOC_IMAGES`, `MAX_DRIVE_IMAGES`,
  `WEB_MAX_IMAGES`, …) and one email is bounded by `MAX_MEDIA_BYTES_PER_EMAIL` (300 MB) and
  `MAX_MEDIA_SECONDS_PER_EMAIL` (180 s). “All images” means all that fit the budget.
- `checklist_id` is attached later (`attach_assets_to_checklist`); it stays empty for
  `needs_human`, `ai_error` and `library_update` emails, which is expected.
- **Live proof, 2026-11-27:** **756** media rows over **738 distinct stored paths**, 0 rows without a
  file, 0 rows with `size=0`, 0 media `picked` rows; the reconciliation indexed 738 files from 186
  canonical folders. `email_links` keeps 1 `picked` report link and the full `all` inventory.

## 7. Status vocabularies (with live counts)

| Column | Values (this file) |
|---|---|
| `runs.status` | `running` · `success` (366) · `needs_human` (5) · `ai_error` (1) · `error` (3) |
| `pipeline_results.status` | `success` (269) · `error` (1) — traces, not verdicts |
| `filter_results.status` | `ok` · `error` |
| `filter_results.outcome` | `ACCEPT` (30) · `EDITOR REVIEW` (5) · `REJECT` · `ERROR` |
| `checklist.emailType` | `press_release` (10) · `report` (3) · `government_summary` · `library_update` (1) · empty (246) |
| `repurpose_runs.status` | `queued` · `pending` · `drafting` · `drafted` · `validated` (18) · `validate-failed` · `HOLD` (2) · `rendered` · `error` |
| `validation_results.level` | `fail` · `warn` |
| `webhook_messages.status` | queue states (`pending`, `processed`, `error`, …) |

## 8. Which table answers which question

| Question | Read |
|---|---|
| Did the email arrive and get processed? | `runs` (+ `pipeline_results.stages`) |
| Why is this article not ready? | `checklist` flags + `pipeline_results.row` / `stages` |
| What did Jev decide? | `filter_results` (latest `id` per `checklist_id`) |
| What happened to article N end to end? | `db.article_timeline(N)` |
| Which links / images did the email carry? | `email_links` / `email_image` with `scope='all'` |
| Which image did repurpose use? | `images` (`selected=1`) or `email_image.chosen=1` |
| Where is the exported draft? | `repurpose_exports` → `repurpose_runs.folder` → `repurpose_inbox/` |
| What did the run cost? | `db.cost_receive_rows()` · `cost_filter_rows()` · `cost_repurpose_rows()` |
| Who changed the rubric? | `filter_config_versions` + `audit_log` |
| Is the Gmail watch healthy? | `gmail_watch.expiration` |

## 9. Common reads

```sql
-- latest 5 checklist rows
select id, subject, readyToFilter, subjectScore, emailType
from checklist order by id desc limit 5;

-- the current verdict for one article
select outcome, weighted, gate, config_hash, created_at
from filter_results where checklist_id = 423 order by id desc limit 1;

-- duplicate subjects (article_hash is set on newer rows)
select article_hash, count(*) from checklist
where article_hash is not null and article_hash <> ''
group by article_hash having count(*) > 1;

-- full inventory of one email
select scope, link_type, role, raw_url from email_links
where message_id = '1a0e...' order by scope, id;
select scope, source, kind, usable, chosen, path from email_image
where message_id = '1a0e...' order by scope, id;

-- queue health
select status, count(*) from webhook_messages group by status;
```

```python
from msme import db
db.article_timeline(423)        # receive → filter → repurpose → validation + events
db.cost_receive_rows()          # tokens per receive run
db.cost_filter_rows()           # tokens per filter verdict
db.cost_repurpose_rows()        # tokens per repurpose run
```

## 10. Reading it safely

```bash
sqlite3 -readonly data/msme.sqlite3
```

```sql
.tables
.schema checklist
.indexes email_links
.headers on
.mode box
select id, subject, messageId, readyToFilter from checklist order by id desc limit 5;
```

- `-readonly` cannot change the file; use it for every inspection.
- Back up **without** copying a live file blindly:

```bash
sqlite3 data/msme.sqlite3 ".backup /tmp/opencode/msme-backup.sqlite3"
```

- Do not delete `-wal` / `-shm` while the app runs.

## 11. What is **not** in the DB

| Data | Where it lives |
|---|---|
| article text, images, originals | `all_emails/<subject>/` |
| settings overrides (`ENABLE_AUTO_*`, modes, model) | `data/settings.json` |
| filter verdict audit log (JSONL) | `data/filter_verdicts.jsonl` |
| repurpose input / built site | `repurpose_inbox/`, `repurpose_site/` |
| engine `run.json`, `draft.md` | `repurpose_inbox/<folder>/` (the DB is a mirror) |
| OAuth / DeepSeek secrets | `creds/`, `.env` — never in git |

## 12. Gotchas

1. **No foreign keys** — deleting a checklist row cascades nothing. Use the code paths.
2. **JSON in TEXT columns** — `stages`, `row`, `gates`, `scores`, `verdict`, `battery`, `run_json`,
   `usage_json`, `payload_json`, `links_json`, `candidates_json`, `snapshot_json`, `before_json`,
   `after_json` are JSON text; parse them in Python.
3. **`filter_results` is append-only** — latest `id` per `checklist_id` is current; history is intended.
4. **`repurpose_runs.folder` is UNIQUE** — one run row per folder; a re-run overwrites it.
5. **`webhook_events.event_id` is UNIQUE** — Pub/Sub retries dedupe here.
6. **`gmail_watch` has exactly one row** (`CHECK id = 1`).
7. **`emailType` is sparse** (246/260 empty) — added after most rows were written.
8. **`emails` is sparse** (14 rows) — it is not a full mirror of `checklist`.
9. **Two places define the 14 columns** (`msme/db.py:_COLUMNS` and `msme/receive/checklist.py:COLUMNS`);
   change both, plus the CSV/report readers.
10. **Schema drift is possible on an old running process** — `init_db` adds columns/indexes at
    startup, so the file catches up on the next run. Check `.schema`, do not assume.

## 13. Changing the schema

1. Edit `msme/db.py:init_db()` — a `CREATE TABLE IF NOT EXISTS` for a new table, or an idempotent
   `ALTER TABLE … ADD COLUMN` for a new column (guarded by `PRAGMA table_info`).
2. Add the same change to `docs/reference/future-mysql/schema_mysql.sql`.
3. Update every reader/writer; keep JSON columns as JSON.
4. Add or update a test (`tests/test_checklist_sqlite.py`, `tests/test_partner_p0.py`, …).
5. Run `python3 -m unittest discover -s tests -p 'test_*.py'` and the syntax check
   `python3 -m compileall -q msme run.py tools tests`.
6. Regenerate the column map: `python3 tools/build_database_diagram.py` (writes
   `database-schema.dot/svg/png`); `tests/test_database_diagram.py` checks every table and edge.
7. Record the decision in `decisions/` and, if the shape changed, update this page.

> `init_db()` now creates `pipeline_results` eagerly (2026-11-22), so a fresh database has all 22
> tables before the first receive run. The table is still created lazily by
> `save/list_pipeline_result` for an older file.

## 14. Indexes and migrations

Declared by `init_db()` (check your copy with `.indexes <table>`):

```sql
CREATE INDEX idx_checklist_message_id        ON checklist(messageId);
CREATE INDEX idx_email_links_msg             ON email_links(message_id);
CREATE INDEX idx_email_links_type            ON email_links(link_type);
CREATE INDEX idx_email_links_msg_scope       ON email_links(message_id, scope);
CREATE INDEX idx_email_links_role            ON email_links(role);
CREATE INDEX idx_email_image_msg             ON email_image(message_id);
CREATE INDEX idx_email_image_msg_scope       ON email_image(message_id, scope);
CREATE INDEX idx_email_image_source          ON email_image(source);
CREATE INDEX idx_sessions_expires            ON sessions(expires_at);
CREATE INDEX idx_attempts_time               ON login_attempts(attempted_at);
CREATE INDEX idx_repurpose_events_folder     ON repurpose_events(folder);
CREATE INDEX idx_stage_runs_article          ON stage_runs(article_id);
CREATE INDEX idx_article_events_article      ON article_events(article_id);
CREATE INDEX idx_validation_results_article  ON validation_results(article_id);
CREATE INDEX idx_images_article              ON images(article_id);
```

Idempotent migrations run on every startup:

| Migration | Effect |
|---|---|
| `runs.model` | adds the model column to old databases |
| `checklist` extras | `replySent`, `replyTo`, `replyAt`, `messageId`, `rfc822MessageId`, `emailType` |
| `checklist.article_hash` | adds and backfills the duplicate/join hash |
| `filter_results` extras | `battery`, `config_hash`, `article_hash`, `article_text`, `article_len` |
| `repurpose_runs.usage_json` | token usage for the cost page |
| `repurpose_runs.article_id`, `repurpose_events.article_id` | article key backfilled from `checklist_id` / folder |
| `email_links` / `email_image` scope columns | the T-058 inventory columns |

## 15. Schema history (why it looks like this)

| Change | Rule it added |
|---|---|
| `D29` (2026-10-26) | SQLite is the sole checklist store; receive no longer writes the Google Sheet |
| `D46` (2026-11-11) | article-keyed tables (`stage_runs`, `article_events`, `validation_results`, `images`), `checklist.article_hash`, `busy_timeout` |
| `T-058` (2026-11-14) | `scope='picked'|'all'` inventory columns in `email_links` / `email_image` |
| `D56` (2026-11-28) | stored-image invariant; media `picked` retired; folder ↔ `email_image` 1:1 |
| `D57` (2026-11-28) | `email_image`: `role` → `selection_role`; dropped `dims_source`, `location`, `is_tracking`, `is_signature`, `is_inline` |
| `D58` (2026-11-28) | table `email_media` renamed to `email_image` (indexes renamed; data preserved) |
| `D59` (2026-11-28) | `email_links`: `role` → `link_role`, `path` → `url_path`; dropped `url`, `anchor`, `is_primary`; email/phone placement |
| `D60` (2026-11-28) | new `email_file` table for archived non-image originals (new runs only, DB only) |
| `T-059` / `D48` (2026-11-21) | no schema change — the receive split kept every write identical |

## 16. Full schema (live dump, 2026-11-26)

The block below is `sqlite3 -readonly data/msme.sqlite3 .schema`, with SQLite's internal
`sqlite_sequence` / `sqlite_stat*` tables removed. `msme/db.py:init_db()` remains the source of truth;
this is what the running file actually contains.

```sql
CREATE TABLE runs (
            id TEXT PRIMARY KEY,
            email_id TEXT,
            subject TEXT,
            status TEXT,
            created_at TEXT,
            error TEXT
        , model TEXT);

CREATE TABLE checklist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT, threadId TEXT, date TEXT, folderId TEXT, folderUrl TEXT, articleFile TEXT, hasArticle TEXT, hasPic TEXT, hasLogo TEXT, hasLogoInArticle TEXT, hasImageInArticle TEXT, subjectMatch TEXT, subjectScore TEXT, readyToFilter TEXT,
            created_at TEXT
        , replySent TEXT, replyTo TEXT, replyAt TEXT, messageId TEXT, rfc822MessageId TEXT, emailType TEXT, article_hash TEXT);

CREATE TABLE pipeline_results (
            run_id TEXT PRIMARY KEY,
            email_id TEXT,
            subject TEXT,
            status TEXT,
            stages TEXT,
            row TEXT,
            created_at TEXT
        );

CREATE TABLE filter_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checklist_id INTEGER,
            run_id TEXT,
            threadId TEXT,
            status TEXT,
            outcome TEXT,
            weighted INTEGER,
            gate TEXT,
            confidence REAL,
            gates TEXT,
            scores TEXT,
            verdict TEXT,
            model TEXT,
            error TEXT,
            created_at TEXT
        , battery TEXT, config_hash TEXT, article_hash TEXT, article_text TEXT, article_len INTEGER);

CREATE TABLE gmail_watch (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            history_id TEXT, expiration INTEGER, topic TEXT, updated_at TEXT
        );

CREATE TABLE webhook_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE, email_address TEXT, history_id TEXT,
            status TEXT, error TEXT, created_at TEXT
        );

CREATE TABLE webhook_messages (
            message_id TEXT PRIMARY KEY,
            event_id TEXT, source TEXT, status TEXT, attempts INTEGER DEFAULT 0,
            error TEXT, created_at TEXT, updated_at TEXT
        );

CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin','editor')),
            active INTEGER NOT NULL DEFAULT 1,
            must_change_password INTEGER NOT NULL DEFAULT 0,
            created_at TEXT, updated_at TEXT, last_login_at TEXT
        );

CREATE TABLE sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            csrf_token TEXT NOT NULL,
            created_at TEXT, expires_at INTEGER NOT NULL,
            ip TEXT, user_agent TEXT
        );

CREATE INDEX idx_sessions_expires ON sessions(expires_at);

CREATE TABLE login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT, ip TEXT, ok INTEGER NOT NULL,
            attempted_at INTEGER NOT NULL
        );

CREATE INDEX idx_attempts_time ON login_attempts(attempted_at);

CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id INTEGER, actor_username TEXT,
            action TEXT NOT NULL, target_type TEXT, target_id TEXT,
            before_json TEXT, after_json TEXT,
            ip TEXT, user_agent TEXT, created_at TEXT
        );

CREATE TABLE filter_config_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            config_hash TEXT NOT NULL,
            snapshot_json TEXT NOT NULL,
            actor_id INTEGER, actor_username TEXT,
            action TEXT NOT NULL,
            restored_from INTEGER,
            created_at TEXT
        );

CREATE TABLE repurpose_exports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            checklist_id INTEGER UNIQUE,
            filter_result_id INTEGER,
            folder TEXT,
            dest TEXT,
            article_hash TEXT,
            config_hash TEXT,
            weighted INTEGER,
            status TEXT,
            exported_at TEXT
        );

CREATE TABLE repurpose_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder TEXT UNIQUE,
            checklist_id INTEGER,
            filter_result_id INTEGER,
            status TEXT,
            model TEXT,
            started_at TEXT,
            finished_at TEXT,
            error TEXT,
            run_json TEXT,
            draft_path TEXT,
            site_path TEXT,
            updated_at TEXT
        , usage_json TEXT, article_id TEXT);

CREATE TABLE repurpose_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder TEXT,
            stage TEXT,
            status TEXT,
            detail TEXT,
            created_at TEXT
        , article_id TEXT);

CREATE INDEX idx_repurpose_events_folder ON repurpose_events(folder);

CREATE TABLE emails (
            message_id TEXT PRIMARY KEY,
            from_name TEXT,
            from_email TEXT,
            subject TEXT,
            received_at TEXT,
            links_json TEXT,
            attachment_count INTEGER DEFAULT 0
        );

CREATE INDEX idx_checklist_message_id ON checklist(messageId);

CREATE TABLE email_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT,
            checklist_id INTEGER,
            link_type TEXT,
            source TEXT,
            confidence REAL,
            candidates_json TEXT,
            created_at TEXT,
            scope TEXT DEFAULT 'picked',
            raw_url TEXT,
            final_url TEXT,
            scheme TEXT,
            host TEXT,
            url_path TEXT,
            anchor_text TEXT,
            link_role TEXT,
            context TEXT,
            is_tracker INTEGER DEFAULT 0,
            is_social INTEGER DEFAULT 0,
            is_unsubscribe INTEGER DEFAULT 0,
            is_asset INTEGER DEFAULT 0,
            resolved INTEGER DEFAULT 0,
            place_index INTEGER,
            place_total INTEGER,
            place_ratio REAL,
            place_zone TEXT,
            place_align TEXT,
            place_container TEXT,
            place_section TEXT,
            place_near_text TEXT,
            place_confidence TEXT
        );

CREATE INDEX idx_email_links_msg ON email_links(message_id);

CREATE INDEX idx_email_links_type ON email_links(link_type);

CREATE TABLE email_image (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT,
            checklist_id INTEGER,
            name TEXT,
            kind TEXT,
            source TEXT,
            selection_role TEXT,
            path TEXT,
            width INTEGER,
            height INTEGER,
            size INTEGER,
            sha1 TEXT,
            usable INTEGER,
            chosen INTEGER,
            created_at TEXT,
            scope TEXT DEFAULT 'picked',
            src TEXT,
            mime TEXT,
            cid TEXT,
            reason TEXT,
            alt TEXT,
            title TEXT,
            place_index INTEGER,
            place_total INTEGER,
            place_ratio REAL,
            place_zone TEXT,
            place_align TEXT,
            place_container TEXT,
            place_section TEXT,
            place_near_text TEXT,
            place_confidence TEXT
        );

CREATE INDEX idx_email_image_msg ON email_image(message_id);

CREATE TABLE email_file (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT,
            checklist_id INTEGER,
            name TEXT,
            mime TEXT,
            size INTEGER,
            sha1 TEXT,
            path TEXT,
            kind TEXT,
            source TEXT,
            created_at TEXT
        );

CREATE INDEX idx_email_file_msg ON email_file(message_id);

CREATE INDEX idx_email_file_source ON email_file(source);

CREATE TABLE stage_runs (
            run_id TEXT PRIMARY KEY,
            article_id TEXT,
            stage TEXT,
            service TEXT,
            status TEXT,
            started_at TEXT,
            ended_at TEXT,
            error_code TEXT,
            error_text TEXT
        );

CREATE TABLE article_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT,
            stage TEXT,
            status TEXT,
            reason_code TEXT,
            reason_text TEXT,
            notes TEXT,
            actor TEXT,
            created_at TEXT,
            payload_json TEXT
        );

CREATE TABLE validation_results (
            result_id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT,
            run_id TEXT,
            rule_code TEXT,
            level TEXT,
            ok INTEGER,
            detail TEXT
        );

CREATE TABLE images (
            image_id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id TEXT,
            path TEXT,
            role TEXT,
            rung TEXT,
            selected INTEGER,
            reason TEXT
        );

CREATE INDEX idx_stage_runs_article ON stage_runs(article_id);

CREATE INDEX idx_article_events_article ON article_events(article_id);

CREATE INDEX idx_validation_results_article ON validation_results(article_id);

CREATE INDEX idx_images_article ON images(article_id);

CREATE INDEX idx_email_links_msg_scope ON email_links(message_id, scope);

CREATE INDEX idx_email_links_role ON email_links(role);

CREATE INDEX idx_email_image_msg_scope ON email_image(message_id, scope);

CREATE INDEX idx_email_image_source ON email_image(source);

```

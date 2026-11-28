# 5 real emails run — the database tables proved end to end

*Reply 2026-11-26 (S20), message 1. Five emails processed live; T-059 closed.*

## 1. The blocker found before the run

The running container was **not** the code on disk:

| Check | Before | After |
|---|---|---|
| Container image | built **2026-11-10** | rebuilt from current source 2026-11-26 |
| `msme/receive/collect.py` inside | **absent** | present |
| `email_links` / `email_media` | **no `scope` columns** | `scope` + inventory columns present |
| `T-059` | open (no live proof) | **closed** |

So the old app would have filled only `runs`, `checklist`, `pipeline_results`, `filter_results`. It was
rebuilt (`docker compose up -d --build`, container recreated because the old compose network label
blocked a plain recreate), `init_db()` migrated the live file, and the five runs then used the current
code. DB backed up first to `/tmp/opencode/msme-before-5-2026-11-26.sqlite3`.

⭐ Decision — §1: nothing to decide; the rebuild is what made the tables below fill.

## 2. The five emails

Sequential, in-container, same calls as the dashboard (`process_email → save_checklist → mark_read`).
Replies and auto-repurpose were **suppressed in-process** for the demo only (no settings file changed).

| # | Email | Checklist | Path taken | Ready | Filter | Links / images (`all`) |
|---:|---|---:|---|---:|---|---:|
| 1 | Asia Record Recognition Night | **428** | 3 Drive candidates → C1 4,844 chars | yes, 95 | **ACCEPT 67** | 21 / 11 |
| 2 | MSIG — SME resilience | **429** | body text, 6,390 chars, no media | no | — | 42 / 6 |
| 3 | OCBC × Hana Bank | **430** | 2 DOCX → C1 6,630 chars | yes, 100 | **ACCEPT 88** | 9 / 8 |
| 4 | Google Workspace pricing | **431** | no article found | no | — | 0 / 0 |
| 5 | 100 MIYE Gala Dinner | **432** | Drive kit, no text candidates | no | — | 23 / 7 |

Every one of the five stage traces now starts with **`assets`** and contains **`collect`** — the two
stages the old image could not produce. Token total: 48,513 (`deepseek-flash`), about **$0.06**.

⭐ Decision — §2: nothing to decide.

## 3. Before / after, table by table

| Table | Before | After | What the run put there |
|---|---:|---:|---|
| `runs` | 370 | **375** | 5 attempts, all `success` |
| `emails` | 9 | **14** | 5 envelopes (from, subject, attachment count) |
| `pipeline_results` | 265 | **270** | 5 stage traces (`assets` → … → `filter`) |
| `checklist` | 255 | **260** | rows 428–432: the 14 columns + `emailType` |
| `email_links` | 1 | **96** | **95 `scope='all'`** + 1 `picked` |
| `email_media` | 6 | **46** | **32 `scope='all'`** + 14 `picked` |
| `filter_results` | 33 | **35** | 2 ACCEPT (67, 88) |
| `repurpose_exports` / `runs` / `events` | 22 / 21 / 29 | **unchanged** | suppressed for the demo |
| `webhook_*`, auth tables | — | **unchanged** | not part of a manual run |

The T-058 inventory is the clearest proof: email 2 alone carried **42 links**, email 5 **23 links**, and
the `picked` shelf stayed curated (1 link, 14 media) while `all` holds everything.

⭐ Decision — §3: nothing to decide.

## 4. What you can look at

- `/checklist.html` → rows 428–432 (flags, score, `emailType`).
- `/flow.html` → each run's stage list with the `collect` and `assets` detail.
- `/logs.html` → the 5 `runs` rows.
- SQL to rerun:

```sql
select id, subject, readyToFilter, emailType, subjectScore
from checklist order by id desc limit 5;

select message_id, scope, count(*) from email_links group by 1,2;
select message_id, scope, count(*) from email_media group by 1,2;

select run_id, status, subject from runs order by created_at desc limit 5;
```

⭐ Decision — §4: nothing to decide.

## 5. Side effects, stated plainly

- The **5 emails are marked read** (real processing).
- **No replies** were sent (suppressed), and **no repurpose export** ran.
- Two articles were accepted (rows 428, 430) but not exported. There are **6** accepted-not-exported
  articles in total (the 2 new + 4 older, three of them Meltwater duplicates); a blanket export would
  create folders for all 6.
- The first attempt aborted on a script import typo before touching any email; its 5 empty `runs` rows
  were removed, no `pipeline_results` / `checklist` rows existed for them. Disclosed here for the record.

⭐ Decision — §5: export the accepted articles now (all 6, duplicates included) or leave them for the
next natural ACCEPT? **Recommend leave** — a targeted 2-article export is the clean way and would need a
small flag; not blocking.

## 6. Files updated after the run

- `docs/workflow/database-schema.{dot,svg,png}` regenerated — the map now shows the `scope` columns.
- `docs/workflow/DATABASE.md`: counts refreshed to 2026-11-26, §16 schema dump regenerated, §6 carries
  the live inventory proof.
- `todo/✅ T-059.md` closed with the 5-run evidence; indexes rebuilt (49 decisions, 6 open todo).
- `NOW.md`: T-059 closed, deployment rule added (rebuild after code changes; source is not hot-reloaded).

⭐ Decision — §6: nothing to decide.

## Recap

| Item | State |
|---|---|
| Running app | rebuilt from current source, healthy |
| Live DB | migrated by `init_db()`; `scope` columns present |
| 5 emails | processed; checklist rows 428–432; all marked read |
| Inventory | `email_links` 96 (95 all) · `email_media` 46 (32 all) |
| Filter | 2 ACCEPT (67, 88); 3 not ready |
| Replies / repurpose | suppressed for the demo |
| `T-059` | **closed** with live proof |

## What I recommend next

Open `/checklist.html` and `/flow.html` for rows 428–432, then decide §5 (leave the 6 accepted articles
or export them). If you want only rows 428 and 430 published, ask for a targeted export and I will add
the flag; that is a small build, low effort. Otherwise nothing is waiting: the receive work is proven
and closed.

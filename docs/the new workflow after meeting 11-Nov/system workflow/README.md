# System workflow — the three stages

*Read this folder as one story: a Gmail press release becomes a published local article.
One app, one process, one database, port **:8899**. Written 2026-11-12 (S17) from the live
code; file references are `path:line` so each claim can be checked.*

## The chain in one picture

```mermaid
flowchart LR
  G[Gmail unread] --> R
  subgraph R[Stage 1 · Receive]
    N[normalize] --> D[decide source] --> F[fetch every source]
    F --> S[collect + select] --> E[extract] --> L[logo scan]
    L --> U{library update?}
    U -- yes --> LU[store + promote<br/>stop here]
    U -- no --> GA[gallery fallback] --> V[verify]
  end
  V --> CK[(checklist row<br/>SQLite)]
  V --> AR[(all_emails/<br/>article + media)]
  V -->|readyToFilter| J
  subgraph J[Stage 2 · Filter]
    JG[3 critical gates] --> JW[11 weighted scores]
    JW --> JO{ACCEPT?}
  end
  JO -- REJECT / EDITOR REVIEW --> STOP[no repurpose]
  JO -- ACCEPT --> EX[export]
  subgraph P[Stage 3 · Repurpose]
    EX --> IN[repurpose_inbox/] --> DR[draft via LLM]
    DR --> VA[validate 23 checks]
    VA -- fail --> RP[re-prompt, bounded] --> DR
    VA -- pass --> BS[build site] --> SITE[repurpose_site/]
    VA -- exhausted --> HOLD[HOLD]
  end
```

## Stage files

| File | Stage | Runs where | Main code |
|---|---|---|---|
| [`../../workflow/RECEIVE-STAGE.md`](../../workflow/RECEIVE-STAGE.md) | Receive — Gmail → article + media + checklist (the single receive reference, `D49`) | in the app | `msme/receive/pipeline.py`, `msme/receive/collect.py` |
| [`02-filter.md`](02-filter.md) | Filter — Jev gates + weighted score | in the app, inside receive | `msme/filtering/filter.py` |
| [`03-repurpose.md`](03-repurpose.md) | Repurpose — export → draft → validate → build | in the app, one worker | `msme/repurpose/` |
| [`04-rules-and-guardrails.md`](04-rules-and-guardrails.md) | The rules the system and its AI obey | everywhere | `AGENTS.md`, `SKILL.md`, registers |
| [`../../workflow/DATABASE.md`](../../workflow/DATABASE.md) | Every table, column, index, migration, join and status (the single database reference, `D50`) | `data/msme.sqlite3` | `msme/db.py` |

## Runtime wiring

- `run.py:19` → `msme/__main__.py:10-22`: start the auto-poll `scheduler`, start the in-process
  `repurpose_runner`, then serve `msme.combined:app` with uvicorn (single worker).
- `msme/combined.py:55-79` dispatches by path: `/health` and legacy `/api/*` to the receive
  dashboard, a fixed filter path set to `filter_service`, everything else to receive.
- `msme/combined.py:82` wraps the whole app in `auth.AuthGate`; the public allowlist is
  `msme/auth.py:38-46` (`/health`, `/login`, `/api/auth/login`, `/webhooks/gmail`, `/auth.js`).

## What each stage writes

| Stage | Writes | Read by |
|---|---|---|
| Receive | `checklist` row, `pipeline_results`, `emails`, `email_links`, `email_media`, `all_emails/<subject>/` | dashboard, filter, export |
| Filter | `filter_results` (full rubric snapshot + `config_hash` + article hash) | checklist, filter history, export |
| Repurpose | `repurpose_exports`, `repurpose_runs`, `repurpose_events`, `run.json`, `draft.md`, `repurpose_site/` | `/repurpose.html`, editor, local site |

All SQLite state is `data/msme.sqlite3`; schema lives in `msme/db.py:59` (`init_db`), and the
acceptance join across stages is `db.article_timeline(id)` (D46).

## Status vocabulary (kept deliberately different per stage)

- **Receive**: `processing…` · `received` · `receive issue` (`needs_human`) · `error` · `old`.
- **Filter**: `ACCEPT` · `REJECT` · `EDITOR REVIEW` · `error` · `—` (not filtered).
- **Repurpose**: `queued` · `pending` · `drafting` · `drafted` · `validated` · `validate-failed`
  · `HOLD` · `rendered` · `error`.

## The invariants that hold the design together

1. **One process, one port, one DB** — no external engine and no `:8765` (D40).
2. **One worker** — the scheduler and the repurpose runner must never double-fire.
3. **Receive never fails because filter failed**; filter errors are recorded on the row.
4. **Deterministic evidence beats AI guesses** for images and subject match.
5. **Media is classified by dimensions**, never by a byte floor (D24); `hasPic` is a photo,
   `hasLogo` is a standalone logo, `*InArticle` is inside the document.
6. **Repurpose never invents facts** — the validator traces every number, quote, date and name
   back to the release and blocks (or warns) when it cannot.
7. **Secrets and live data stay out of git and replies** (`creds/`, `data/`, `emails/`,
   `all_emails/`, `.env`).

## How to prove this document is still true

```bash
python3 -m compileall -q msme run.py tools tests
python3 -m unittest discover -s tests -p 'test_*.py'
curl -s localhost:8899/health
```

Counts and statuses in this folder are structural, not snapshots — for live numbers read the
dashboard (`/checklist.html`, `/repurpose.html`), never a markdown file.

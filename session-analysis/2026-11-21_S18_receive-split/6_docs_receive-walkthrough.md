# Receive stage — one detailed walkthrough with diagrams

*Reply 2026-11-21 (S18), message 6. No code changed.*

## 1. What was created

**`docs/workflow/RECEIVE-STAGE.md`** — 553 lines, **10 Mermaid diagrams**, written against the code as
it stands after `T-059`/`D48` (source fetching in `collect.py`, pipeline orchestrating). It is listed in
`docs/INDEX.md` under `workflow/` next to the older historical pages.

The sections, in reading order:

1. **One picture, one email** — the whole stage as a single flow, with the three AI calls marked.
2. **What starts a run** — dashboard button, 5-minute poll (off by default), Gmail webhook queue and the
   Workflow Lab dry run, all meeting at one pipeline.
3. **The stages the Workflow page sees** — all 23 trace keys in order, each mapped to its file.
4. **Stage by stage** — normalize, decide, the collect decision tree, select, extract, media by
   dimensions, N-2 library update, N-1 gallery, verify + readiness, settle.
5. **How a run can end** — state diagram: success · not-ready · library update · needs_human · ai_error ·
   error, with what each writes, replies and filters.
6. **What gets written** — ER diagram of `checklist`, `email_links`, `email_media`, `runs`,
   `pipeline_results`, `filter_results`; the 14 columns; the `picked` vs `all` split.
7. **Failure rules in one table** — one line per situation and why it ends that way.
8. **How to watch a run** — the pages, the API and three read-only SQL queries.
9. **Which file does what** — the receive folder as a tree, with `collect.py` marked as the station.
10. **Why it looks like this** — the decisions from D24 to T-059, and what is still parked.

The diagrams are: the end-to-end flow, the entry points, the collection decision tree, the image
logo/photo rule, the library-update gate, the readiness formula, the settle sequence, the outcome state
machine, the data model, and the inventory split.

⭐ Decision — §1: nothing to decide.

## 2. Every number in it was read from the code this session

| Claim in the doc | Verified against |
|---|---|
| 23 stage keys and their order | the `stages[...]` writes in `pipeline.py` and `collect.py` |
| 14 columns and their order | `checklist.COLUMNS` |
| caps (30 PDF pages, 150k chars, 10/25 images, 60/25 MB, 8 MB body image, 200 px, top 4) | `msme/config.py` |
| logo vs photo thresholds (300 / 150 / 500 px, 3:1) | `extract._kind_from_bytes` |
| gallery tiers 1–6 + ambiguity | `gallery.match` |
| library-update gate (400 chars, phrases, negatives) | `library_update.classify` |
| default Gmail query `in:inbox is:unread -category:promotions` | `gmail.py` |
| poll off by default, 5 minutes | `config.ENABLE_AUTO`, `SCHEDULE_MINUTES` |
| `pipeline.py` 1,074 lines · `collect.py` 971 lines | `wc -l` |

No test run was needed — the document changes no code. `compileall` and the 312-test suite from the
T-059 build still stand.

⭐ Decision — §2: nothing to decide.

## 3. What it deliberately leaves out

- **Filter internals** (Jev, the 3 Critical Gates, the 11 scores) — one diagram line only; that is
  `docs/filter/`.
- **Repurpose** — receive only *hands off*; the engine and publish are `docs/repurpose/` and `D40`.
- **History** — the old `RECEIVE-STAGES-EXPLAINED.md`, `WORKFLOW.md` and `ARCHITECTURE.md` stay as
  written (`D5`); the new page says explicitly that it wins where they disagree.

⭐ Decision — §3: nothing to decide.

## 4. Still open from the previous reply

`T-059` cannot be closed until one **live email** runs through the restarted app (the server on `:8899`
is still the pre-change process). Options unchanged: **A** restart and run one email now (recommended),
or **B** schedule the restart for later.

⭐ Decision — §4: A or B? Blocks only closing `T-059`; nothing else waits on it.

## Recap

| Item | State |
|---|---|
| `docs/workflow/RECEIVE-STAGE.md` | created — 553 lines, 10 diagrams |
| `docs/INDEX.md` | new line under `workflow/`; the old page marked historical |
| Code | untouched |
| Verification | every number traced to code this session |
| Live email proof (`T-059`) | still owed |

## What I recommend next

Read `docs/workflow/RECEIVE-STAGE.md` top to bottom; §4 is the part that answers "why did this email
come out like that". If a diagram does not match how you think about it, that is a wording fix in one
file — tell me which section and I will adjust it. Keep effort low for that; the only medium-effort
item still waiting is §4 option A (restart + one live email).

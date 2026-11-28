# One receive document — older receive docs archived

*Reply 2026-11-22 (S19), message 1. Docs only; no code changed.*

## 1. What was moved

You asked for **one** receive document. `docs/workflow/RECEIVE-STAGE.md` is now the only one in
`docs/`. The rest were moved **unchanged** to `delet/old-docs/receive/` (the project's existing
manual-review archive — nothing was hard-deleted):

| Moved out of `docs/` | Was |
|---|---|
| `RECEIVE-STAGES-EXPLAINED.md` | a second stage-by-stage explanation |
| `RECEIVE-WORKFLOW-7-EMAIL-EXAMPLES.md` | seven real-email walkthroughs (2026-10-29) |
| `WORKFLOW-RECEIVE-TO-PUBLISH.md` | a second end-to-end receive flow |
| `WORKFLOW.md` | historical end-to-end receive reference |
| `MEDIA-SOURCE-DECISION.md` | source-routing detail (now §4.3 of the new doc) |
| `receive_feedback.md` | the receive measurement batch |
| `01-receive.md` + `11-part-receive-set/` (12 files) | the post-11-Nov receive set |

A `README.md` in the archive folder lists each item and says plainly: **not maintained, not for
"how does receive work today"**.

⭐ Decision — §1: nothing to decide; this is what you asked for.

## 2. What deliberately stayed

- `docs/workflow/ARCHITECTURE.md` — the whole system, not the receive stage (kept in place per `D5`).
- `CODE-MAP.md`, `DATABASE-FLOW.md` — package map and database, used by other stages too.
- `docs/new-rules/N-*.md` — signed-off rule specs that decisions link to.
- `docs/meetings/`, `docs/operations/`, `docs/filter/`, `docs/repurpose/` — records, not receive guides.

`D5` is **not repealed**: the moved files were not edited, so their content is still "as written".
Only their location and status changed. That is recorded in **`decisions/D49.md`**.

⭐ Decision — §2: nothing to decide.

## 3. Where the single reference is enforced

- `docs/INDEX.md` lists `workflow/RECEIVE-STAGE.md` as **the single receive reference**, and carries one
  archive note naming the moved files and where they went. The old rows and the `receive/` section are
  gone.
- `docs/the new workflow after meeting 11-Nov/system workflow/README.md` now links its Receive row
  straight to `../../workflow/RECEIVE-STAGE.md` (link checked: resolves and exists).
- `RECEIVE-STAGE.md` no longer links to any archived page; its intro says where the archive is.
- `docs/repurpose/IMAGE_GUIDE.md` pointed at `receive_feedback.md`; it now points at the archived copy.

⭐ Decision — §3: nothing to decide.

## 4. Verification

- `find docs -iname '*receive*' -name '*.md'` → **exactly one**: `docs/workflow/RECEIVE-STAGE.md`.
- `delet/old-docs/receive/` holds 5 tracked docs + `receive_feedback.md` + `01-receive.md` + the 12-file
  11-part set + the archive README (19 files).
- `python3 tools/build_register_indexes.py` → `decisions=48`, `todo=59` (7 open); `D49` is in
  `decisions/INDEX.md`.
- No code, test, prompt or static page referenced any of the moved files (checked `msme/`, `static/`,
  `tools/`, `run.py`), so nothing in the running app changes.
- Meeting transcripts still mention the old names — those are historical records and were left alone.

⭐ Decision — §4: nothing to decide.

## 5. One choice left

`delet/` is gitignored and described as "manual review". Because the tracked docs were moved there, the
next commit will show them as deleted from the repository.

- **A — keep the archive (recommended):** they stay readable on this machine and recoverable from git
  history; the live tree has one receive doc.
- **B — delete permanently:** `rm -rf delet/old-docs/receive/` after you have skimmed it; note the
  untracked `01-receive.md` + 11-part set would then be gone for good (they were never in git).

⭐ Decision — §5: A or B? Not blocking.

## Recap

| Item | State |
|---|---|
| `docs/workflow/RECEIVE-STAGE.md` | the only receive doc in `docs/` |
| 19 files | moved unchanged to `delet/old-docs/receive/` |
| `docs/INDEX.md` · system-workflow README · IMAGE_GUIDE | updated, links verified |
| `decisions/D49.md` | recorded; indexes rebuilt |
| Code / tests | untouched |

## What I recommend next

Skim `delet/old-docs/receive/README.md` once, then choose §5 A (keep) or B (delete). After that the
receive shelf is closed: `docs/workflow/RECEIVE-STAGE.md` is the one page to read. Thinking effort: none.

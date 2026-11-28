# T-059 / D48 — Receive collection station built

*Reply 2026-11-21 (S18), message 4. Covers `todo/✅ T-059.md`, `decisions/D48.md`.*

## 1. What you asked for, and what was built

You chose **A**: freeze the receive stage's behaviour with a test, then lift the source collection out
of the giant function. Both are done.

- **The seatbelt first** — `tests/test_pipeline_order.py` (3 tests, written and passing *before* any code
  moved). For an attachment article, a Drive media kit and a library update it pins:
  - the exact stage sequence the Workflow page receives;
  - the checklist row's key set (14 columns + the underscore keys);
  - that a dry run performs **zero** database writes.
- **The collection station** — new `msme/receive/collect.py`:
  - `collect.run(model, decision, ...) -> Collection`;
  - `Collection` holds the attachments, the candidate pool and shortlist, every image group per source,
    the source→URL maps, the media kit, the needs-human reason and the extra inventory rows;
  - `Collection.inventory_kwargs(...)` is now the **one** definition of the T-058 asset-inventory call,
    so the three save points (normal, library update, ai_error) stop repeating 14 arguments;
  - the source helpers moved with it: attachments, doc photos, Drive kit/file/Google Doc, Box, OneDrive,
    web pages, body `<img>`, asset links, candidate ranking.

⭐ Decision — §1: nothing to decide; this is the option you picked.

```mermaid
flowchart LR
    subgraph BEFORE["Before — one function"]
        A["_run_pipeline<br/>1,350 lines"] --> B["fetch 9 sources<br/>+ rank"]
        B --> C["select / verify"]
        C --> D["archive / reply / save"]
    end
    subgraph AFTER["After — same route, separate desks"]
        E["pipeline<br/>1,074 lines"] --> F["collect.run<br/>971-line module"]
        F --> G["select / verify"]
        G --> H["archive / reply / save"]
    end
```

## 2. Measured result

| Check | Before | After |
|---|---|---|
| `pipeline.py` | 1,843 lines | **1,074 lines** |
| `_run_pipeline` body | 1,350 lines | ~770 lines moved out |
| Inventory calls repeating 14 args | 3 | **0** (one `inventory_kwargs`) |
| Tests | 309 pass | **312 pass** (8 skipped) |
| `compileall` (`msme`, `run.py`, `tools`, `tests`) | clean | **clean** |

The full suite was run after the move: `python3 -m unittest discover -s tests -p 'test_*.py'` →
`Ran 312 tests … OK (skipped=8)`.

⭐ Decision — §2: nothing to decide; the numbers are the proof of the safe slice.

## 3. What did **not** change

- The stage names and their order — the Workflow page and the live trace see the same events.
- The 14-column checklist row, its string values, and the `_status` / `_media` / `_link` extras.
- The archive folders, the reply behaviour, the filter hand-off, and every fetch rule (Drive, Box,
  OneDrive, web, body, asset links, dimension checks).
- `dashboard.py`, `msme/legacy/main.py` and the two archive stores — untouched; they stay parked under
  `T-006` / `T-007`.
- Two collateral edits, both to keep references truthful: `tests/test_collect_select.py` now imports the
  ranking/link helpers from `collect`, and the Workflow Lab purpose map points at `collect.py` for
  "Download attachments" and "Rank the candidates".

⭐ Decision — §3: nothing to decide.

## 4. The one thing still owed — a live email

The app on `:8899` **is up** (`/health` → ok) but it is the process started *before* this change, so it
has not run `collect.py` at all. The three fixtures cover the stage order, the row and the dry-run
writes, but not a real Drive/Box/OneDrive/web body.

So `T-059` stays `open` with one named proof: restart the app, let one real email run, and check that the
Workflow trace shows the same stages and the row is the same shape. That costs one email's AI calls.

Options:

- **A — prove it now (recommended):** restart `run.py`, process one live email, record the email id and
  trace in `todo/✅ T-059.md`, then close it. About 10 minutes, one email's DeepSeek cost.
- **B — let the next scheduled receive prove it:** no restart now; the next 5-minute poll runs the new
  code only after a restart, so this still needs a restart at some point.
- **C — leave it open and revisit later:** acceptable, but the code then sits unexercised.

⭐ Decision — §4: do we restart the app and run one live email now (A), or schedule the restart for
later (B)? **Does not block anything else; needed before `T-059` can be closed.**

## 5. Parked this turn

- **Floorplan** (`haydenschmitty/floorplan`): assessment stands — trial it in a throwaway clone
  (`/tmp/opencode/floorplan-msme`), because the agent jobs can read `.env` / `creds/*.json`. Not raised as
  a decision; no build depends on it.

⭐ Decision — §5: ✅ nothing to decide.

## Recap

| Item | State |
|---|---|
| `tests/test_pipeline_order.py` | added — 3 characterization tests, passing before and after |
| `msme/receive/collect.py` | added — `Collection`, `run()`, moved helpers, `inventory_kwargs` |
| `msme/receive/pipeline.py` | 1,843 → 1,074 lines; header updated; same stages and row |
| `tests/test_collect_select.py` | import updated to `collect` |
| `msme/receive/workflow_lab.py` | purpose map points at `collect.py` |
| `todo/✅ T-059.md` · `decisions/D48.md` | created; indexes rebuilt (59 todo, 47 decisions) |
| `NOW.md` | updated 2026-11-21 (S18) |
| Verification | `compileall` clean · **312 tests OK** · `/health` ok (old process) |
| Live email proof | **owed** |

## What I recommend next

Stay in this session and do §4 option **A**: restart the app on `:8899`, run one live email, paste its
run id and stage list into `todo/✅ T-059.md`, then mark it `closed` and rebuild the indexes. Thinking
effort: low — it is an observation run, not a design step. If you would rather not touch the live
service now, say **B** and I will leave `T-059` open with the proof note.

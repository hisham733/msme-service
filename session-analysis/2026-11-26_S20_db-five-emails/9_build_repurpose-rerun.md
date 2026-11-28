# Re-run button added — HOLD folders only

*Reply 2026-11-26 (S20), message 9. Small UI + one server guard; no engine change.*

## 1. What you can click now

`/repurpose.html` has a new **action** column in the Runs table. A **Re-run** button appears **only**
when the row's status is `HOLD` or `validate-failed` — the two statuses that mean “stuck at validation”.
Validated, rendered, pending and drafted folders get no button.

Clicking it asks first, and the confirm box shows:

- what will happen — *draft again with the LLM (old draft kept as `draft.prev.md`), validate again,
  rebuild the site*;
- **the failing checks right now** (e.g. `NO_CONTACTS_BOILERPLATE: found phone`);
- a warning when **every** failure is an image check (`FEATURED_*`) — a re-draft cannot add a picture,
  so it will HOLD again.

Then it posts `POST /api/repurpose/run?folder=…`, waits for the engine to finish (polls every 3 s,
~10 min cap), and refreshes the table.

⭐ Decision — §1: nothing to decide; this is the click you asked for.

## 2. The rule is enforced on the server too

Hiding a button is not a guard, so the endpoint now refuses anything that is not stuck:

| Request | Result |
|---|---|
| `folder` is `HOLD` / `validate-failed` | run starts (or `started:false` if the engine is busy) |
| `folder` is validated / rendered / pending / drafted | **409** — “not stuck at validation (status: …)” |
| `folder` does not exist | **404** |
| path-like name (`../`, `a/b`) | **400** |
| no `folder` | unchanged: runs the next **pending** folder |

Status comes from the folder contract (`run.json` + `draft.md`) via `runner.folder_status()` — not from
the DB mirror, which can lag. The rule lives in `runner.RERUN_STATUSES`, so it is one place to change.

⭐ Decision — §2: nothing to decide.

## 3. Verification

- **Tests:** `325 tests, OK` (was 317; +8) — new `tests/test_repurpose_rerun.py` (guard: 409/404/400,
  HOLD starts, no-folder still runs pending) and two runner tests (`folder_status` / `rerun_allowed`).
- `compileall` clean.
- Container **rebuilt and recreated**; `/health` ok.
- **Live guard check** in the running app: a validated folder → **409**, a missing folder → **404**,
  `../etc` → **400**; the three HOLD folders report `HOLD`; no draft was touched.
- The served page in the image contains the action column and the Re-run button.

⭐ Decision — §3: nothing to decide.

## 4. What a re-run does, and what it does not

It re-drafts, validates with the bounded re-prompts, rebuilds the site from the validated folders, keeps
the previous draft as `draft.prev.md`, and updates `repurpose_runs` (upsert) + `repurpose_events`
(append).

Not included on purpose:

- **validate-only** (free) — it would repeat the same failure unless the rubric changed;
- **image fixes** — ACCA and Meltwater have no usable picture; their button warns that a re-draft will
  HOLD again until the media is fixed;
- **automatic re-run after a refilter** — a refilter still only writes `filter_results`;
- the **6 accepted-but-unexported** articles are unchanged; they need an export, not a re-run.

⭐ Decision — §4: nothing to decide.

## 5. Try it

The page lists three HOLDs; **Tourism Malaysia** is the one whose failure is copy (a phone in the
boilerplate), so it is the honest test. The other two are image HOLDs — clicking them is allowed but
will warn and HOLD again.

⭐ Decision — §5: do you want me to run the **Tourism** re-run now (one draft call) and report the
result, or will you click it yourself?

## Recap

| Item | State |
|---|---|
| `/repurpose.html` | action column + guarded **Re-run** button |
| `POST /api/repurpose/run?folder=` | 409/404/400 guard; pending behaviour unchanged |
| `runner.folder_status` / `rerun_allowed` | new helpers, statuses in one place |
| Tests | 325 OK (+8) |
| Deployment | image rebuilt, container recreated, health ok |
| `D51` | recorded; indexes rebuilt (50 decisions) |

## What I recommend next

Click **Re-run** on **Tourism Malaysia** (or let me run it) and watch the row change to `validated` or
stay `HOLD` with the new failing checks. After that, the only open repurpose item is the 6 accepted
articles waiting for an export. Thinking effort: none.

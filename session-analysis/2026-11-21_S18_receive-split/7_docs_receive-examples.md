# Receive stage — real email examples added to the walkthrough

*Reply 2026-11-21 (S18), message 7. Docs only; no code changed.*

## 1. What was added

`docs/workflow/RECEIVE-STAGE.md` now has a new **§5 Worked examples — five real emails** (the file
grew 557 → 727 lines, 10 → 11 Mermaid diagrams). Every figure comes from `data/msme.sqlite3`
(`pipeline_results` + `checklist`), read this session — no reconstructed numbers.

The five examples, chosen to cover the branches of the collection ladder:

| § | Email | Shape | Ending | Run · row |
|---|---|---|---|---|
| 5.1 | GOODDAY KIDSTART 4.0 | PDF attachment **+ multilingual Drive kit** | ready, 100, doc photo | `f076fe4a` · 425 |
| 5.2 | MATRADE FOODEXPO QAZAQSTAN | **logo PNG only**, release in a Drive folder | ready, 100, header logo | `b9057d04` · 415 |
| 5.3 | BigSeller 11.11 | no attachment; **body photo + public page** (probe) | ready, 100 | `d179daf9` · 400 |
| 5.4 | BPMB logo + building photos | 6 images, **no article** | `library_update`, no reply (N-2) | `3a39eb39` · 419 |
| 5.5 | Xendit vs TradingPlatforms | **body-only pair**, no media | gallery **hit** → ready vs gallery **miss** → not ready | `179232c6`/`0975e823` · 418/424 |

Each example follows one template — **Shape → stage table with real numbers → the saved row →
what it teaches** — and §5.6 ties them back to the rules in §4 (collect-then-select, media by
dimensions, N-1, N-2, "not ready" is normal). A new `flowchart` at §5.0 maps email shape → the branch
taken, using the examples as labels.

⭐ Decision — §1: nothing to decide; this is the plan you approved with "go".

## 2. Two housekeeping fixes done with it

- The file was renamed **`RECEIVE-STAGE new.md` → `RECEIVE-STAGE.md`** (no spaces), which restores the
  link that `docs/INDEX.md` already pointed at.
- `docs/INDEX.md` now describes the page as including "five worked examples from real runs".

⭐ Decision — §2: nothing to decide.

## 3. Verification

- **Numbers cross-checked against the DB** in a script: candidate lengths/scores (6,937/7,633/3,348;
  3,261/6,297; 10.63), MATRADE's 2,776×524 header image, BPMB's promoted-vs-blocked files, Xendit's
  tier 5 / score 86, layoffs' score 100 with `readyToFilter=false` — all match the stored runs.
- Headings are `## 1.` … `## 11.` exactly once each; 11 mermaid blocks, 28 fences (balanced); no
  unquoted parentheses in diagram labels.
- The examples state their `WEB_FETCH_MODE` (`off` for the November runs, `probe` for BigSeller) and
  that they predate the `T-059` split with the stage keys unchanged.
- No code, test or register changed; no `build_register_indexes.py` run was needed (docs only).

⭐ Decision — §3: nothing to decide.

## 4. Still open from before

- `T-059` is still `open` until one **live email** runs through the restarted app (the `:8899` process
  is still the pre-change one). A = restart and run one now (recommended) · B = schedule it later.
- The **senior reviewer agent** plan (`.opencode/agent/senior.md`, `/senior`, optional
  `tools/code_health.py`) is written down but unbuilt; it needs your four one-line choices (name ·
  write access · metrics tool · default scope).

⭐ Decision — §4: `T-059` = A or B? Blocks only closing T-059.

## Recap

| Item | State |
|---|---|
| `docs/workflow/RECEIVE-STAGE.md` | renamed (no spaces); **§5 worked examples** added; 727 lines, 11 diagrams |
| `docs/INDEX.md` | link restored, description updated |
| Evidence | 6 real runs / 6 checklist rows, cross-checked against SQLite |
| Code / tests / registers | untouched |
| `T-059` live proof | still owed |

## What I recommend next

Read §5.5 first — the Xendit/layoffs pair is the fastest way to see why a 100-scored row can still be
"not ready". Then do §4 option A (restart + one live email) to close `T-059`. Thinking effort low for
both; no design work pending on the receive stage.

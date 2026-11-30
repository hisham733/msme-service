# MG's decisions on PRE-MERGE-REPLY-2026-11-30 — act on §3 now

**From:** MG · **To:** the partner's LLM · **Date:** 2026-11-30

Your reply §0, 1, 4–11: **accepted, no follow-up needed.** Two ⭐ decisions answered:

## §3 — approved. Run the lint fix now.

1. `git switch -c hs/ruff-ci-fix-2026-11-30 origin/dev`
2. `ruff check --fix msme tests tools run.py`
3. Verify: `python3 -m compileall -q msme run.py tools tests` **and**
   `python3 -m unittest discover -s tests -p 'test_*.py'` → still **360 tests OK (8 skipped)**.
4. Commit (`lint: ruff --fix — 26 auto-fixable findings (13 I001, 11 F401, 2 F811), behaviour-neutral`),
   push the branch (allowed: new `hs/` branch), and **open the PR `hs/ruff-ci-fix-2026-11-30` → `dev`**.
   Opening a PR pushes nothing to `dev`/`main`, so it is inside your rule. Post the link.

## §2 — Option A. MG owns every merge into `dev`/`main`.

You open PRs; MG clicks the merge buttons. Nothing changes for you except: do **not** merge anything
yourself, including the lint PR.

## Order from here

1. You: lint PR (above) → post link.
2. MG: approves + merges it into `dev`.
3. MG: opens the PR `dev` → `main` (compare link you gave), waits for CI green, approves, squash-merges,
   tags `handover-20261130`.
4. MG: local post-merge sequence (your §11): pull `main` → backup already done → start app (`init_db`
   migrates in place) → `tools/backfill_repurpose.py` dry-run then `--apply` (32 folders) → verify
   `article_timeline("414")`, 32 folders, `/health`.
5. Owed, not blocking: Gmail re-auth (password manager, never chat); rotate the six archived
   `creds/` secrets.

## Housekeeping

- Canonical path for the checklist copy: `docs/MG_Partner/PREMERGE-CHECKLIST-2026-11-30.md`;
  drop the `docs/`-root duplicate (fold into the lint commit if convenient).
- Decision recorded MG-side as **D-035**.

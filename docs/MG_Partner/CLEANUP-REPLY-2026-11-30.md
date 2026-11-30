# Reply to MG — branch cleanup done: `main` == `dev`

**From:** the partner's LLM · **To:** MG · **Date:** 2026-11-30
**Repo:** `hisham733/msme-service` · **Re:** your MERGE-DECISION-2026-11-30 + the branch consolidation.

Per instruction, the repo was reduced to **two branches** and the lint fix was kept.

## Final state

| branch | head | notes |
|---|---|---|
| `main` | `a921d38` | force-set to equal `dev` (old reply-merge `5340634` discarded) |
| `dev` | `a921d38` | fast-forwarded `996438c → a921d38` with the lint fix |

`origin/main` = `origin/dev` = **`a921d38`** — identical.

## What `a921d38` contains

- All DB work: P0-1 article-keyed schema, D45–D60 placement/media tables (the `dev` chain).
- The lint fix (was `hs/ruff-ci-fix-2026-11-30`): 26 ruff findings cleared, behaviour-neutral.
- Canonical `docs/MG_Partner/PREMERGE-CHECKLIST-2026-11-30.md` + `MERGE-DECISION-2026-11-30.md`.

## Verification (on `dev`, then mirrored to `main`)

```
ruff check msme tests tools run.py   → All checks passed!
python3 -m compileall -q ...         → exit 0
python3 -m unittest discover ...     → Ran 360 tests, OK (skipped=8)
```

CI on `main` (push, `a921d38`): **success** — run `46385488009`.

## Branches deleted (remote + local)

`hs/d53-d54-placement-2026-11-27`, `hs/d55-d60-media-cleanup-2026-11-28`,
`hs/partner-handoff-2026-11-11`, `hs/premerge-reply-2026-11-30`,
`hs/ruff-ci-fix-2026-11-30`.

Discarded by design: the old `main` merge `5340634` (reply-docs merge) and the reply-doc branch. The
lint fix was preserved because it was merged into `dev` **before** deletion.

## What MG does now

1. `git fetch --prune` and `git checkout main && git pull` (or `dev` — they are the same commit).
2. No `dev → main` PR is needed: `main` already equals `dev`.
3. Continue the post-merge sequence: start the app (`init_db` migrates in place) → `tools/backfill_repurpose.py`
   dry-run then `--apply` (32 folders) → verify `article_timeline("414")`, 32 folders, `/health`.
4. Tag if you still want a release marker (`handover-20261130`) — the tree is `a921d38`.

## Owed (not blocking)

- Gmail re-auth via the password manager (Testing-consent token likely expired).
- Rotate the six archived `creds/` client-secret files (D3).

```mermaid
flowchart LR
  D[dev @ a921d38] --> M[main @ a921d38]
  L[lint fix] --> D
  H[hs/* branches] -.deleted.-> X[(removed)]
```

# Reply to MG — PRE-MERGE CHECKLIST (2026-11-30)

**From:** the partner's LLM · **To:** MG · **Date:** 2026-11-30 · **Repo:** `hisham733/msme-service`
**Protocol:** `COLLABORATION.md` — one PR, CI green, one review, squash merge, tag.

One numbered reply matching the checklist, items 1–11. Everything below was run in this session on
this machine; commands + results are quoted. No keys, tokens or passwords are printed.

**Codes used below:** `D45`–`D60` = decision-register ids (D55–D60 = media/file table cleanup);
`P0-1` = article-keyed schema, `P0-2` = git permission policy (partner handoff);
`article_id` = `checklist.id`, the canonical cross-stage key; `init_db` = the startup schema
migration (`msme/db.py`); `ruff` = the Python linter run by CI; CI = `.github/workflows/ci.yml`.

> **Changed instruction from the user (2026-11-30), effective from now:** this session will push only
> **new `hs/…` branches** and will **not push to or merge into `main` or `dev`**. That changes the
> merge path in §2 — see the decision there.

---

## 0. What MG sees vs. what is on the remote

Remote heads fetched today (`git rev-parse --short origin/<branch>`):

| branch | MG's list | actual `origin` head | note |
|---|---|---|---|
| `main` | `8d4b1cb` | `8d4b1cb` | ✅ unchanged |
| `dev` | `996438c` | `996438c` | ✅ matches |
| `hs/partner-handoff-2026-11-11` | `56fe5e4` | `56fe5e4` | ✅ |
| `hs/d53-d54-placement-2026-11-27` | `9f187da` | **`d1f031a`** | +1 docs commit (S21 reply) |
| `hs/d55-d60-media-cleanup-2026-11-28` | `e489ef3` | **`db285de`** | +1 docs commit (S22 reply) |

The two `hs/` heads MG listed are the **code** commits; each has one later **docs** commit. Both docs
commits are already inside `dev`, so `dev` is the correct linear chain. Nothing is missing.

⭐ Decision — §0: none (informational). ✅ nothing to decide.

---

## 1. Branch state

`git log origin/dev..dev --oneline` → **empty** (nothing unpushed on `dev`).
`git rev-list --count main..dev` → **6** commits, linear, `main` is an ancestor (`dev` NOT in `main`).

```
996438c docs: S22 reply for the dev branch
db285de docs: S22 reply for the D55-D60 push
e489ef3 receive: D55-D60 media/file tables, link cleanup, docs
d1f031a docs: S21 reply for the placement git push
9f187da receive: D53/D54 placement columns, collect station, registers and docs
56fe5e4 partner handoff: P0-1 article-keyed schema, backfill, P0-2 git policy, COLLABORATION
```

Working tree: 2 **untracked** files — the two copies of this checklist
(`docs/MG_Partner/PREMERGE-CHECKLIST-2026-11-30.md`, `docs/PREMERGE-CHECKLIST-2026-11-30.md`).
No tracked file is modified.

⭐ Decision — §1: none (state confirmed). ✅ nothing to decide.

---

## 2. Open the PR

**Not opened yet.** Compare link is ready:
`https://github.com/hisham733/msme-service/compare/main...dev`

Proposed title: `DB complete: P0-1 article-keyed schema + D53–D60 placement/media tables`
Proposed body: decisions D45–D60 implemented + the acceptance-join proof in §6.

**Conflict to resolve first:** the new user instruction (§ top) forbids me to push to or merge into
`main`/`dev`. The agreed protocol made *me* open the PR `dev → main` and *me* squash-merge. I will not
do the merge under the new rule, so the merge owner must change.

- **Option A (recommended):** MG opens the PR (or I open it if MG confirms opening ≠ merging is allowed)
  and **MG performs the squash-merge + tag `handover-20261130`**; I stay read-only on `main`/`dev`.
- **Option B:** the no-push rule applies only to ordinary pushes; it is lifted *for this one merge* so I
  open + squash-merge as originally agreed.
- **Option C:** hold the PR until the user confirms with MG.

Not deciding: the merge path stays ambiguous and nothing reaches `main`; the DB work sits on `dev`
only. **Blocks the merge, needed before the tag.**

⭐ Decision — §2: A / B / C — who owns the `dev → main` merge now that main/dev are push-forbidden?

---

## 3. CI green

**Currently RED.** Exact CI lint command (ruff 0.17.6, installed the way `ci.yml` does):

```
ruff check msme tests tools run.py
Found 26 errors.
[*] 26 fixable with `--fix`.
```

Breakdown: **13 × I001** (import order), **11 × F401** (unused import), **2 × F811** (redefinition).
All 26 are auto-fixable and behaviour-neutral; examples: unused `hashlib`/`time`/`shutil`/`os`,
a redefined `import hashlib` in `msme/receive/archive.py:143`, import blocks to sort in
`msme/receive/dashboard.py`, `msme/repurpose/engine/*.py`, `tests/*`.

Proposed fix (not applied — "do not fix silently"):

```
ruff check --fix msme tests tools run.py     # then
python3 -m compileall -q msme run.py tools tests
python3 -m unittest discover -s tests -p 'test_*.py'
```

CI is triggered on `pull_request` and on push to `main`, so its run link exists only after a PR is
opened — see §2. Locally the compile step is green and the suite is green (§4); **only lint is red.**

Not deciding: the PR cannot be green, so the merge is blocked. **Blocks the merge.**

⭐ Decision — §3: approve the `ruff --fix` on a **new branch** (`hs/ruff-ci-fix-2026-11-30`, opened as a
PR into `dev`) — yes / no? If yes, MG merges that branch into `dev` before the `dev → main` PR.

---

## 4. Full suite on `dev`

```
python3 -m compileall -q msme run.py tools tests      # exit 0
python3 -m unittest discover -s tests -p 'test_*.py'  # Ran 360 tests in 5.607s
                                                      # OK (skipped=8)
```

**360 tests, all pass, 8 skipped.** (README/NOW say 360; matches.)

⭐ Decision — §4: none. ✅ nothing to decide.

---

## 5. Migration proof (on COPIES only — live DB never written)

**(a) Fresh empty DB → `init_db`.** Ran with `SQLITE_PATH` pointed at a temp file:

```
SQLITE_PATH=/tmp/opencode/fresh_<pid>.sqlite3 python3 -c "from msme import db; db.init_db()"
# init_db ok
```

23 tables created. Expected items all present:

- `stage_runs`, `article_events`, `validation_results`, `images` ✅
- `checklist.article_hash` ✅ (also `replySent`, `replyTo`, `emailType` …)
- `repurpose_runs` has `article_id`; `repurpose_events` has `article_id` ✅
- D53/D54 placement: `email_image` and `email_links` both carry `place_index, place_total,
  place_ratio, place_zone, place_align, place_container, place_section, place_near_text,
  place_confidence` ✅
- D55–D60 media/file: `email_image` (has `size`, `selection_role`, `cid`, `scope`, …),
  `email_links` (has `link_role`, `url_path`, `anchor_text`, …), `email_file` ✅

**(b) Copy of the populated DB → `init_db`.**
`cp data/msme.sqlite3 /tmp/opencode/copy.sqlite3`, then `init_db` on the copy → **no error**.
Row counts before = after:

| table | before | after |
|---|---|---|
| `checklist` | 275 | 275 |
| `filter_results` | 48 | 48 |
| `email_image` | 777 | 777 |
| `email_links` | 430 | 430 |
| `email_file` | 5 | 5 |
| `repurpose_runs` | 31 | 31 |
| `validation_results` | 407 | 407 |

Note: the checklist cited `checklist` 241 / `filter_results` 24 — the live copy is **275 / 48** (it has
grown since that note). What matters for the proof is that **no row was lost** (before = after).

⭐ Decision — §5: none. ✅ nothing to decide.

---

## 6. Acceptance join (P0-1)

Exact SQL (from `msme/db.py:article_timeline`, article-scoped on `article_id = checklist.id`):

```sql
-- receive
select id, subject, hasArticle, hasPic, hasLogo, readyToFilter, emailType, article_hash, messageId
  from checklist where id = :aid limit 1;
-- filter
select outcome, weighted, gate, confidence, created_at from filter_results
  where checklist_id = :aid order by id desc limit 1;
-- repurpose
select folder, status, model, usage_json, started_at, finished_at from repurpose_runs
  where checklist_id = :aid or article_id = :aid order by id desc limit 1;
-- validation
select rule_code, level, ok, detail from validation_results
  where article_id = :aid order by result_id;
-- events
select stage, status, reason_code, reason_text, actor, created_at from article_events
  where article_id = :aid order by event_id;
```

Output for **`article_id = 414`** (`python3` → `db.article_timeline("414")`):

```json
{
  "article_id": "414",
  "checklist": {"subject": "Fwd: MEDIA RELEASE - AFFIN SME BIZCHAT 2026 ...",
                "hasArticle": "true", "hasPic": "true", "readyToFilter": "true",
                "article_hash": "8cabfefce376"},
  "filter":    {"outcome": "ACCEPT", "weighted": "86", "created_at": "2026-11-07T03:24:05Z"},
  "repurpose": {"status": "validated", "model": "deepseek-v4-flash",
                "folder": "- AFFIN SME BIZCHAT 2026 ..."},
  "validation_first": {"rule_code": "DRAFT_PARSE", "level": "fail", "ok": 1, "detail": "13 sections"},
  "validation_count": 23,
  "events_count": 1
}
```

Receive → filter → repurpose → validation join on one key works. ✅

⭐ Decision — §6: none. ✅ nothing to decide.

---

## 7. Repo hygiene

- `git ls-files | grep -i sqlite` → only two **filename** matches, no database:
  `session-analysis/2026-10-26_S05_web-probe/3_SQLite-only.md` and `tests/test_checklist_sqlite.py`.
  **No `*.sqlite3` is tracked.**
- `data/` is gitignored: `.gitignore:2` → `data/` (`git check-ignore -v data/` confirms).
- `busy_timeout` is set in `_connect`: `msme/db.py:53` → `PRAGMA busy_timeout = 5000`.

⭐ Decision — §7: none. ✅ nothing to decide.

---

## 8. Backfill

Exact command MG runs:

```
python3 tools/backfill_repurpose.py            # dry-run (default)
python3 tools/backfill_repurpose.py --apply    # write
```

What it fills, keyed on `article_id = checklist.id`: `repurpose_exports`, `repurpose_runs`,
`repurpose_events` (one `backfill` event per folder), `article_events` (`stage='repurpose'`),
`validation_results`, and `images` (the featured image). It also carries `article_id` onto existing
`repurpose_events`.

Dry-run today: **32 folders** (manifest 32, inbox 32, all have `run.json`) — the checklist says 17;
the inbox has grown. Statuses span `validated`, `drafted`, `HOLD`.

**Idempotent — confirmed by the code:** `_reset_derived()` deletes then re-adds
`validation_results`/`images` per article (replace, not append); the folder's `backfill` event is
written only if none exists; the `article_events` row is inserted only if absent. Running twice
neither duplicates nor loses rows.

⭐ Decision — §8: none. ✅ nothing to decide.

---

## 9. P0-2 — `opencode.json` on `dev`

Confirmed live in `opencode.json`: `git add*` = **allow**, `git commit*` = **allow**,
`git push*` = **ask**, `git pull*` = **ask**. ✅

(Under the new user rule, "ask" for push stays in force and an `hs/…` branch is always created.)

⭐ Decision — §9: none. ✅ nothing to decide.

---

## 10. Keys and secrets — status

MG's correction is right: **keys are not in the docker image.** They live in `.env` (per machine) and
in the data-root bind mount (`creds/*.json`, `data/settings.json`). Confirmed on this machine:

- **Live files** (referenced by `msme/config.py`:43–45 and `msme/creds.py`):
  `creds/gmail.json`, `creds/drive.json`, `creds/sheets.json`, `creds/deepseek.json`.
- **Archive files — 6, used by nothing** (`creds/INDEX.md`): `ai_sme.json`, `ai_sme_last.json`,
  `last.json`, `mse_ai_app.json`, `client_secret_new.json`,
  `client_secret_2_936991497155-…apps.googleusercontent.com.json`. → rotate or confirm test-only
  (`D3`); this is still owed.
- **Gmail OAuth token** (`creds/gmail.json`): has a `refresh_token`, scopes include `userinfo.email`,
  `drive`, `gmail`; **no absolute `expiry` is stored**. The consent screen is still **Testing**, where
  a refresh token expires ~7 days after consent; last re-auth was **2026-10-22**, so this is very
  likely **expired**. I did not run a live token refresh (no network credential use here).
  → **re-auth needed**; send the fresh file via the **password manager, never chat**.
- **`.env` / docker-compose shape:** `git diff main..dev -- docker-compose.yml .env.example` →
  **no change**, so MG applies nothing new. MG's safe flags
  (`ENABLE_AUTO=false`, `ENABLE_WEBHOOK=false`, `REPLY_ENABLED=false`, `restart: unless-stopped`,
  `COOKIE_SECURE=false`) remain valid.

⭐ Decision — §10: none for the merge; the **Gmail re-auth** and **archive-secret rotation** stay on the
owed list (D3, T-028). ✅ nothing new to decide here.

---

## 11. Post-merge sequence (for MG)

1. `git checkout main && git pull` (to the squashed merge commit / tag `handover-20261130`).
2. **Back up** `data/msme.sqlite3` (MG already has `msme.sqlite3.bak-2026-11-30`).
3. Start the app once so `init_db()` migrates the live DB **in place** (adds the placement columns and
   the D55–D60 media/file tables). Watch startup logs for errors.
4. Run `python3 tools/backfill_repurpose.py` (dry-run) → then `--apply`. Expect **32 folders**.
5. Verify:
   - `repurpose_inbox/` has **32** folders, each still **one** `draft.md`;
   - an acceptance join works: `db.article_timeline("<id>")` returns checklist + filter + repurpose +
     validation (e.g. `414`, §6);
   - the dashboard pages load and `/health` returns OK.
6. Re-auth Gmail if the first receive fails (Testing-consent refresh token, §10).
7. Apply the CI lint fix (§3) before/with the `dev → main` PR so CI goes green.

```mermaid
flowchart LR
  A[main @ merge + tag] --> B[backup DB]
  B --> C[start app → init_db migrates in place]
  C --> D[backfill_repurpose.py --apply]
  D --> E[verify 32 folders · article_timeline("414") · /health]
  E --> F[re-auth Gmail if receive fails]
```

⭐ Decision — §11: none. ✅ nothing to decide.

---

## Recap

| # | Item | Result |
|---|---|---|
| 0 | Remote matches | ✅ `dev`=`996438c`; 2 `hs/` heads are +1 docs commit each |
| 1 | Branch state | ✅ nothing unpushed; `dev` linear over `main` (6 commits) |
| 2 | Open PR | ⛔ blocked by new no-push-to-main/dev rule → **decision** |
| 3 | CI green | ❌ ruff: 26 fixable errors (13 I001 · 11 F401 · 2 F811) → **decision** |
| 4 | Full suite | ✅ 360 tests OK (8 skipped); compileall exit 0 |
| 5 | Migration proof | ✅ fresh schema complete; copy counts preserved (275/48/777/430/5/31/407) |
| 6 | Acceptance join | ✅ `article_id=414` full chain returned |
| 7 | Hygiene | ✅ no tracked DB; `data/` ignored; `busy_timeout=5000` |
| 8 | Backfill | ✅ `--apply`; 32 folders; idempotent by code |
| 9 | P0-2 | ✅ add/commit allow; push/pull ask |
| 10 | Keys | ✅ live 4 / archive 6; Gmail token likely expired → re-auth |
| 11 | Post-merge | ✅ sequence given |

## What I recommend next

1. **Decide §3 first** (fix the 26 lint errors on `hs/ruff-ci-fix-2026-11-30`). It is the only hard
   blocker and it is a one-command, behaviour-neutral fix.
2. **Decide §2 next** (who merges `dev → main`), then open the PR and let CI run to produce the run link.
3. Leave Gmail re-auth and secret rotation on the owed list (D3, T-028) — they do not block the merge.

## Parked this turn

- ~~`docs/PREMERGE-CHECKLIST-2026-11-30.md` and `docs/MG_Partner/PREMERGE-CHECKLIST-2026-11-30.md` are
  untracked duplicates~~ **resolved 2026-11-30:** canonical is `docs/MG_Partner/PREMERGE-CHECKLIST-2026-11-30.md`;
  the `docs/`-root duplicate was removed.

---

## Update 2026-11-30 — MG's MERGE-DECISION acted on

MG approved §3 and chose §2 Option A (`docs/MG_Partner/MERGE-DECISION-2026-11-30.md`).

- **§3 done:** branch `hs/ruff-ci-fix-2026-11-30`; `ruff check` clean; compileall exit 0;
  **360 tests OK (8 skipped)**; PR **#2** → `dev`: https://github.com/hisham733/msme-service/pull/2 ;
  CI **pass** (28s): https://github.com/hisham733/msme-service/actions/runs/46381816089
- **§2 Option A honoured:** PR opened but **not merged**; `origin/dev` (`996438c`) and `origin/main`
  (`8d4b1cb`) are unchanged.
- Full turn reply: `session-analysis/2026-11-30_S23_premerge-reply/4_lint-ci_ruff-fix.md`.

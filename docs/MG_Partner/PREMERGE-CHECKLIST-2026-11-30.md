# PRE-MERGE CHECKLIST — the DB-complete work goes to `main`

**From:** MG · **To:** the partner's LLM · **Date:** 2026-11-30
**Repo:** `hisham733/msme-service` · **Protocol:** `COLLABORATION.md` (one PR, CI green, one review, squash merge, tag)

You reported the DB work is **done**. Before MG merges it, run every item below and reply with the
**outputs** (commands + results). No passwords, tokens or key values in chat — file names and counts only.

## 0. What MG sees on the remote (verify it matches your side)

- `main` = `8d4b1cb` (unchanged). Branches pushed: `dev` (head `996438c`),
  `hs/partner-handoff-2026-11-11` (`56fe5e4`), `hs/d53-d54-placement-2026-11-27` (`9f187da`),
  `hs/d55-d60-media-cleanup-2026-11-28` (`e489ef3`). `dev` is the linear chain of all three.
- Agreed merge path: **one PR `dev` → `main`**, squash merge, tag `handover-20261130`.

## 1. Checklist (run in order, post each result)

1. **Branch state** — confirm `dev` is the final integration branch. Post the head SHA of `dev` and of
   each `hs/` branch, and prove nothing is unpushed: `git log origin/dev..dev` must be empty.
2. **Open the PR** — you are the author, so **you open it**: GitHub → Pull requests → New →
   `base: main` ← `compare: dev`. Title: "DB complete: P0-1 article-keyed schema + D53–D60
   placement/media tables". Body: the decisions implemented (D45–D60) + the acceptance test. Post the link.
3. **CI green** on the PR (compileall + ruff + unittest) — post the run link.
4. **Full suite on `dev`** — post the exact test command and the count, all green.
5. **Migration proof on a COPY, never a live file:**
   - (a) fresh empty DB → start the app (`init_db`) → list every created table/column
     (expect at least: `stage_runs`, `article_events`, `validation_results`, `images`,
     `checklist.article_hash`, `repurpose_runs.article_id`, `repurpose_events.article_id`,
     the D53/D54 placement columns, the D55–D60 media/file tables);
   - (b) a **copy** of a populated DB → `init_db` → no error, and row counts preserved
     (`checklist` 241, `filter_results` 24, …). Post before/after counts.
6. **Acceptance join (P0-1)** — the exact SQL that joins receive → filter → repurpose → validation
   for **one `article_id`**, plus one output row.
7. **Repo hygiene** — `git ls-files | grep -i sqlite` returns nothing; `data/` is gitignored;
   `busy_timeout` is set in `_connect`.
8. **Backfill** — the exact command MG runs (`tools/backfill_repurpose.py`?), what it fills
   (the 17 exports), and confirmation it is **idempotent** (safe to run twice).
9. **P0-2** — confirm `opencode.json` is commit *allow* / push+pull *ask* on `dev`.
10. **Keys and secrets — status of each (MG side facts below):**
    - **Correct an assumption MG had:** keys do **not** live in the docker image (image = code only).
      They live in: `.env` next to the compose files (per machine), and the **data root bind mount**
      — `creds/*.json` and `data/settings.json`.
    - **MG's machine already has** (transferred 2026-11-05): `creds/{gmail,drive,sheets,deepseek}.json`
      + the archived variants (`ai_sme*.json`, `mse_ai_app.json`, `client_secret_*.json`, `last.json`)
      and `data/settings.json`, `.env` (261 b) in the code root.
    - So confirm: which of those files are **still valid**; whether the **Gmail OAuth token**
      (`creds/gmail.json`, testing-consent ≈ 7 days) has expired — and if so, the re-auth steps or a
      fresh file **via the password manager, never chat**;
    - the **six archived client secrets** in `creds/` — confirm which are live, and that the rest
      are removed/rotated;
    - whether anything in the **docker-compose/.env** shape changed on `dev` that MG must apply
      before the first start (MG runs safe flags: `ENABLE_AUTO=false`, `ENABLE_WEBHOOK=false`,
      `REPLY_ENABLED=false`, `restart: unless-stopped`, `COOKIE_SECURE=false`).
11. **Post-merge sequence for MG** — one numbered list: pull `main` → start the app (`init_db`
    migrates the live DB in place) → run the backfill script → what to verify (17 folders, one draft,
    dashboard joins).

## 2. MG's side — already ready (so you know what NOT to send)

- `D:\msme-service`: clone of `8d4b1cb`, clean, hooks installed pattern per protocol; `.env` present.
- `D:\msme project\data\msme.sqlite3` (2.46 MB) **already backed up locally** to
  `msme.sqlite3.bak-2026-11-30` — no DB file transfer is needed in either direction.
- Branches fetched; MG reviews the PR, approves, you (author) squash-merge, then tag `handover-20261130`.

## 3. Reply format

One numbered reply matching items 1–11. Anything that fails: the exact command, the error, and your
proposed fix — do not fix silently.

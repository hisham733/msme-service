# Receive details — 11 files under `receive/`

*Reply 2026-11-12 (S17), message 4.*

## 1. What was built

Created:
`docs/the new workflow after meeting 11-Nov/system workflow/receive/`

| File | Covers |
|---|---|
| `README.md` | the three intake doors, one-screen stage order, reading order |
| `01-intake-and-queue.md` | Gmail query, push webhook + OIDC, polling, dedupe, one worker, mark read, recovery |
| `02-normalize.md` | email model, `cleanBody`, `linksFound`, tracker/redirect resolution, body `<img>` URLs, link-guard |
| `03-decide.md` | AI step 1: input, output keys, why it is only a hint |
| `04-fetch-attachments-and-text.md` | download all attachments, PDF/DOCX text, 30-page/150k caps, candidate creation |
| `05-fetch-external-sources.md` | Drive folder/file/Doc, OneDrive, Box, web, body images, asset links, release-doc scoring, every cap |
| `06-collect-and-extract.md` | candidate pool, deterministic pre-rank, AI step 2, fallbacks, `needs_human` clearing |
| `07-media-classification.md` | dimensions, logo/photo/banner rules, PDF vector header logos, DOCX header vs body, usable logo |
| `08-library-update-and-gallery.md` | N-2 detection/storage/promotion, N-1 tiers, ambiguity guard, decision tree |
| `09-verify-and-readiness.md` | AI step 3, `_finalize`, deterministic overrides, exact ready formula, `ai_error` guard |
| `10-archive-media-and-checklist.md` | archive layout, `email_media`, report/speech capture, row, save order, reply |
| `11-failures-statuses-and-limits.md` | every end state, statuses, all limits/defaults, debug map, proving tests |

The parent `01-receive.md` is now a one-page pointer to `receive/README.md`; the parent
`README.md` links to the folder. `docs/INDEX.md` already lists the parent folder.
⭐ Decision — §1: nothing to decide.

## 2. Accuracy sources

Written from the code, not from older docs: `pipeline.py` (all 1 730 lines), `normalize.py`,
`gmail.py`, `decide.py`, `extract.py`, `verify.py`, `checklist.py`, `reply.py`, `drive_fetch.py`,
`web_fetch.py`, `onedrive_fetch.py`, `box_fetch.py`, `gallery.py`, `library_update.py`,
`archive.py`, `report_link.py`, `gov_summary.py`, `media_index.py`, `scheduler.py`,
`receive_queue.py`, `webhook_gmail.py`, `config.py`, `paths.py`.

Where the old docs and the code disagree, the code wins; the files quote real defaults and
say that `data/settings.json` / `.env` can override them (for example the web-fetch mode).
⭐ Decision — §2: nothing to decide.

## 3. Verification

- Markdown only: no `.py`, test, register or config file was changed.
- Relative-link check across all docs in the folder: **0 broken links**.
- No count or live value is asserted as permanent; live numbers stay on the dashboard/DB.
- No secret was copied into any file.
⭐ Decision — §3: nothing to decide.

## Recap

| Item | State |
|---|---|
| `receive/` folder | ✅ 12 markdown files (README + 11) |
| Parent links updated | ✅ |
| Broken links | 0 |
| Code/tests touched | none |

## What I recommend next

Do the same split for **filter** (gates, weights, routing, config precedence) only if you want
the same depth there; otherwise the next useful step is a one-page `receive/00-cheatsheet.md`
that maps each stage to its DB table and dashboard page for support work. Small follow-up in
this session; no compaction needed.

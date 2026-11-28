# S21 · five live emails + database report

**Report:** `docs/operations/RECEIVE-RUN-2026-11-27-five-emails.md`
**Proof:** 5 runs success; **345 tests OK**; Docker rebuilt; `/health` ok.

## 1. Five emails ran (probe mode, auto-filter + auto-repurpose on)

| Checklist | Email | Receive | Filter | media all/picked | links placed/all |
|---:|---|---|---|---:|---:|
| 440 | Listicle used car | ready, pic | ACCEPT 70 | 18 / 3 | 21 / 26 |
| 441 | Tune Protect 3Q26 | ready, pic+logo | ACCEPT 85 | 7 / 4 | 10 / 19 |
| 442 | Al Salam / Al Aqar | not ready | — | 4 / 0 | 9 / 13 |
| 443 | Asia Record Book | ready, pic | EDITOR REVIEW 50 | 7 / 6 | 14 / 21 |
| 444 | MSIG SMEs | ready, in-article image | ACCEPT 76 | 6 / 3 | 21 / 28 |

All 5 `runs` = success. Tokens 64,601 (DeepSeek flash).

⭐ Decision — §1 ✅ nothing to decide.

## 2. Database delta

`checklist` +5 · `runs` +5 · `pipeline_results` +5 · `emails` +5 · `email_media` **+58** ·
`email_links` **+107** · `filter_results` +4 · `repurpose_exports` +3. `images`, `stage_runs`,
`validation_results` unchanged.

Placement coverage: images **58/58 (100%)**; links **75/107 (70%)** — the missing 32 are plain-text
`email` (15) and `phone` (17) rows.

⭐ Decision — §2 ✅ nothing to decide.

## 3. Found and fixed one bug after the batch

Checklist 440's 3 body photos sit in one single-cell `<td>`; all stored `ratio=0.1116`, zone `header`.
`placement._zone_offset` now uses the row offset only for **multi-cell** rows; stacked single-cell blocks
use each image's own offset. New test; **345 tests**, image rebuilt. The 440 rows keep the pre-fix value
(raw HTML is not archived).

Open gaps: **P1** plain email/phone rows have no placement; **P2** inline `cid:` images are `all` scope
only (not `picked`/archive).

⭐ Decision — §3: `T-? = P1` (small fix) · `P2` yes/no · neither. One line answers it.

## 4. Recap

| Item | State |
|---|---|
| 5 live runs (440–444) | done, success |
| Placement stored on all new image rows | yes |
| Placement on links | 70% (email/phone gap) |
| Zone bug (single-cell stack) | fixed, future runs |
| 3 ACCEPT exported | 440, 441, 444 |
| Cost | tokens recorded; filter cost separate |

## What I recommend next

**Carry on in this session** for **P1** (small, clear, testable) with medium effort. **P2** needs a
decision first (does “all images in the email” include Gmail inline `cid:` parts in `picked`/archive?).

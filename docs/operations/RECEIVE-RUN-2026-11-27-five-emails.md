# Five live receive runs + placement — 2026-11-27

*A run record, not a reference. How receive works is `docs/workflow/RECEIVE-STAGE.md`; the placement
rule is `decisions/D54.md`. This page records one real batch: what the pipeline did and exactly which
database rows each email added.*

**Context.** `D53`/`D54` were live and the image was rebuilt from the current source. Five newest unread
emails not already in `emails`/`runs` were processed sequentially **inside the container** with the same
calls the dashboard/queue uses: `pipeline.process_email → checklist.save_checklist → gmail.mark_read`.
`WEB_FETCH_MODE=probe`; auto-filter was on (4 judged); auto-repurpose was on (3 exported). Bodies are not
reproduced; every fact below comes from `checklist`, `runs`, `pipeline_results`, `email_media`,
`email_links`, `filter_results` and `repurpose_exports`.

## 1. The batch

| # | Checklist | Run | Email | Receive | Filter | media all / picked | links all / placed |
|---:|---:|---|---|---|---|---:|---:|
| 1 | **440** | `96bb2171` | Listicle — Buying Your First Used Car | ready · pic yes | **ACCEPT 70** | 18 / 3 | 26 / 21 |
| 2 | **441** | `f7518817` | Tune Protect Group 3Q26 results | ready · pic + logo | **ACCEPT 85** | 7 / 4 | 19 / 10 |
| 3 | **442** | `141d2b5f` | Al Salam / Al Aqar 3QFY2026 | **not ready** (no pic) | — | 4 / 0 | 13 / 9 |
| 4 | **443** | `cc83eca5` | Asia Record Book Launch | ready · pic yes | **EDITOR REVIEW 50** | 7 / 6 | 21 / 14 |
| 5 | **444** | `1bfef492` | MSIG — SME resilience | ready · in-article image | **ACCEPT 76** | 6 / 3 | 28 / 21 |

All five `runs` rows finished **success** with an empty error. Tokens (extract/verify path, DeepSeek
flash): 16,382 · 16,366 · 14,392 · 6,941 · 10,520 = **64,601 total**. Filter cost is separate.

## 2. What happened to the database

Counts before → after (host `data/msme.sqlite3`, the same file the container uses):

| Table | Before | After | Δ | What was written |
|---|---:|---:|---:|---|
| `checklist` | 267 | 272 | **+5** | rows 440–444 (14-col flags + `emailType`) |
| `runs` | 382 | 387 | **+5** | one run per email, all `success` |
| `pipeline_results` | 277 | 282 | **+5** | the full stage trace per run |
| `emails` | 18 | 23 | **+5** | the envelope (sender/subject/links/attachment count) |
| `email_media` | 136 | 194 | **+58** | 42 `scope='all'` + 16 `scope='picked'` |
| `email_links` | 225 | 332 | **+107** | every link occurrence, `scope='all'` |
| `filter_results` | 41 | 45 | **+4** | 3 ACCEPT + 1 EDITOR REVIEW (442 not ready) |
| `repurpose_exports` | 27 | 30 | **+3** | ACCEPT checklists 440, 441, 444 → `status=exported` |
| `images` | 19 | 19 | 0 | partner-handoff table, not used by receive |
| `stage_runs` | 0 | 0 | 0 | partner timeline, not used by receive |
| `validation_results` | 407 | 407 | 0 | repurpose validation, not run in receive |

```mermaid
flowchart LR
  E[5 unread emails] --> P[pipeline.process_email]
  P --> CL[(checklist +5)]
  P --> RN[(runs +5)]
  P --> PR[(pipeline_results +5)]
  P --> EM[(emails +5)]
  P --> ME[(email_media +58<br/>placement)]
  P --> LK[(email_links +107<br/>placement)]
  P --> FR[(filter_results +4)]
  FR -->|ACCEPT| RX[(repurpose_exports +3)]
```

## 3. Placement coverage (the new columns)

**`email_media` — 58/58 rows have `place_zone` (100%).**

| `place_zone` | rows | meaning |
|---|---:|---|
| `attachment` | 17 | attached image file |
| `header` | 12 | in-body header or `<header>` (includes 3 Listicle body rows — pre-fix, see §4) |
| `document` | 10 | image inside an attached PDF/DOCX |
| `linked` | 9 | Drive/other linked source |
| `body` | 6 | positioned body image |
| `top` | 2 | upper body |
| `footer` | 1 | footer |
| `bottom` | 1 | lower body |

Confidence: high 54 · medium 3 · low 1. `place_section` filled on 7 rows, `place_near_text` on 6.

**`email_links` — 75/107 rows have placement (70%).**

| `place_zone` | rows |
|---|---:|
| `header` | 29 |
| *(none)* | **32** |
| `footer` | 16 |
| `bottom` | 16 |
| `resolved` | 7 |
| `top` | 5 |
| `middle` | 2 |

The 32 missing rows are exactly the **plain-text contact rows**: 15 `email` and 17 `phone`.
Anchors (`html_href`), `mailto`, `tel` and resolved trackers all get a position.
Confidence: low 41 · medium 19 · high 15 · none 32. `place_section` on 9 rows, `place_near_text` on 68.

**Per-email shape**

| Checklist | media sources (`scope='all'`) | picked sources | link types (placed/total) |
|---|---|---|---|
| 440 | body 3 · doc_embed 8 · drive 3 · html_img 4 | body 3 | http 18/18 · mailto 2/2 · tel 1/1 · email 0/2 · phone 0/3 |
| 441 | attachment 3 · doc_embed 4 | email_attachment 4 | http 2/2 · mailto 7/7 · tel 1/1 · email 0/5 · phone 0/4 |
| 442 | doc_embed 4 | — | http 6/6 · mailto 1/1 · tel 2/2 · email 0/1 · phone 0/3 |
| 443 | attachment 3 · html_img 1 · web 3 | email_attachment 3 · web 3 | http 10/10 · mailto 3/3 · tel 1/1 · email 0/3 · phone 0/4 |
| 444 | attachment 2 · doc_embed 2 · html_img 2 | email_attachment 2 · doc_embed 1 | http 7/7 · mailto 12/12 · tel 2/2 · email 0/4 · phone 0/3 |

## 4. Findings

1. **Fixed after the batch — single-cell stacked images shared one ratio.** In checklist 440 the three
   body photos sit in one `<td>`; all three stored `place_ratio=0.1116` and `place_zone=header`.
   `placement._zone_offset` now uses the row offset only when a row has **more than one cell**; a
   stacked single-cell block uses each image's own offset. Added
   `test_single_cell_stack_uses_each_image_offset`; **345 tests pass** and the image was rebuilt.
   The 440 rows keep the pre-fix value (re-parsing needs the raw HTML, which is not archived).
2. **Plain email/phone rows have no placement (open, P1).** 32 of 107 link rows in this batch.
   `placement.link_map` scans `<a>` anchors and http/www text only; `collect_links` extracts plain
   email/phone from `bodyText` without an offset. Small fix: pass the regex match offset to
   `_new_link_row` and derive zone/ratio/near-text.
3. **Inline `cid:` images are `scope='all'` only (open, P2).** `picked` and the archive get downloaded
   body images and attachments, not Gmail inline parts. This is why row 439's 4 body images appeared
   only in `all`.
4. **`place_section` is sparse (7 media, 9 links).** Most emails use tables/bold text, not `<h1>`–`<h4>`.
   Expected, not a bug.
5. **Attachment / document / linked rows have empty `place_align`.** No horizontal position exists for
   them; zone/container is the meaningful value.
6. **One not-ready and one borderline.** 442 has no photo and no usable logo → `readyToFilter=false`,
   so no filter and no export. 443 is `EDITOR REVIEW 50` (`gate=BORDERLINE`) → no export.
7. **Three ACCEPT articles exported** (440, 441, 444) by the auto-repurpose path; the engine runner may
   build them next.

## 5. What to do next

- **P1** — give plain email/phone link rows placement (small).
- **P2** — decide whether inline `cid:` body images belong in `picked`/the archive (medium).
- Optionally re-run checklist 440's email after the zone fix if you need corrected placement for those
  three photos; that creates a new checklist row and run.

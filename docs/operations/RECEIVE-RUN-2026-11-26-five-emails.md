# Five real receive runs — 2026-11-26

*A run record, not a reference. How receive works is `docs/workflow/RECEIVE-STAGE.md`; the tables are
`docs/workflow/DATABASE.md`. This page keeps the evidence of one real batch: what each email was, what
the pipeline did with it, and which tables received which facts.*

**Context.** The service had been running an image from **2026-11-10** (no `msme/receive/collect.py`, no
T-058 `scope` columns). It was rebuilt from the current source, `init_db()` migrated the live file, and
these five unread emails were then processed sequentially inside the container with the same calls the
dashboard uses (`process_email → save_checklist → mark_read`). Replies and auto-repurpose were
suppressed **in-process** for this batch. Bodies are not reproduced; the facts below come from
`pipeline_results`, `checklist`, `email_links`, `email_media` and `filter_results`.

| # | Checklist | Run | Email | Shape | Result |
|---:|---:|---|---|---|---|
| 1 | **428** | `c7619e4b` | Asia Record Recognition Night | Drive kit: 3 DOCX (EN/BM/ZH) + 9 photos | **ready 95** · ACCEPT 67 |
| 2 | **429** | `97ccb2a7` | MSIG — SME resilience | release pasted in the body, no media | article yes · **not ready** |
| 3 | **430** | `a02b9620` | OCBC × Hana Bank | 6 attachments: 3 DOCX/DOC + 2 photos + logo | **ready 100** · ACCEPT 88 |
| 4 | **431** | `1b3e4bee` | Google Workspace pricing | a service notice, no release | **no article** |
| 5 | **432** | `4d41ae8e` | 100 MIYE Gala Dinner | Drive folder with **photos only** | **no article**, pic yes |

Every trace starts with `assets` (the T-058 inventory is saved before any AI) and contains `collect`
(the station that only exists in the current code).

```mermaid
flowchart LR
    E1["Asia Record"] --> K["Drive kit<br/>3 docs + 9 photos"] --> R1["C1 English<br/>4,844 chars"] --> Y1["ready 95<br/>ACCEPT 67"]
    E2["MSIG"] --> B["body text<br/>6,390 chars"] --> Y2["article, no media<br/>not ready"]
    E3["OCBC"] --> A["6 attachments<br/>2 text candidates"] --> R3["C1 English<br/>6,630 chars"] --> Y3["ready 100<br/>ACCEPT 88"]
    E4["Google notice"] --> N1["no article"] --> Y4["not ready"]
    E5["MIYE"] --> K2["Drive photos only"] --> N2["no article"] --> Y5["not ready<br/>pic yes"]
```

---

## 1. Asia Record Recognition Night — checklist 428

**Identity:** message `1a210965d8d76ff2`, received 2026-11-26 05:23 UTC, from Editor MSME. One
attachment `image.png` (168,535 B) and a Google Drive folder.
**Run:** `c7619e4b-c8f6-4f7d-9b8d-28c3c79c5e3d`.

| Stage | What happened |
|---|---|
| `decide` | The attachment is only an image, so it chose the Drive folder; confidence 0.78. |
| `load_attachments` | 1 file, no text extracted. |
| `drive_fetch` | **3 DOCX** — English 4,845 chars, Malay 5,515, Chinese 1,532 — and **9 images**; the kit's own pick was the Malay doc. |
| `collect` | 3 candidates: **C1 English 4,844** (score 12.43), C2 Malay 5,514 (11.29), C3 Chinese 1,531 (5.48). |
| `extract` | **C1**, `drive_link`, 4,844 chars, confidence 0.99 — “English is preferred”. |
| `logo_scan` | no logo/photo inside a document (the kit is PDF-less DOCX with no embedded images). |
| `gallery` | skipped — `hasPic=true`. |
| `verify` | headline “Asia Record Celebrates 487 Achievements at Second Recognition Nite”; match true, basis `coverage` 1.0; article/pic true; score 95; **ready**. |
| `archive` | 10 images, 3 originals (the three DOCX). |
| `filter` | **ACCEPT, 67**; 3R gates 0.01–0.02; strongest scores: geographic 0.96, source 0.95, substance 0.88. |

**Inventory:** 21 links — roles `other` 9 · `web` 8 · `internal` 2 · `drive` 2; types `http` 12 ·
`phone` 4 · `email` 2 · `mailto` 2 · `tel` 1. Media: 11 — 9 Drive images (`unknown`), 1 attachment
photo, 1 HTML logo. The publish shelf (`picked`) holds just `image.png`.

**Why:** the release was in the cloud, in three languages. The AI chose English even though the kit had
pre-selected Malay and the Malay text was longer — language and subject overlap win over length.

---

## 2. MSIG — SME resilience — checklist 429

**Identity:** message `1a21094c50b5b0e9`, from Editor MSME. No attachments, no media-kit link.
**Run:** `97ccb2a7-5461-45c0-aee8-0c5021dc13a6`.

| Stage | What happened |
|---|---|
| `decide` | “No files are attached; the press release is pasted inline”; no link; confidence 0.92. |
| `collect` | **0 candidates** — the body is the release, not a fetched source. |
| `extract` | `email_body`, 6,390 chars, confidence 0.95. |
| `logo_scan` / `gallery` | nothing in a document; gallery **miss** — “no alias matched”. |
| `verify` | article true, subject **100** exact, but `hasPic`, `hasLogo`, `hasImageInArticle` all false → **not ready**. |
| `filter` | skipped — “not ready to filter”. |
| `archive` | `article.md` only, 0 images, 0 originals. |

**Inventory:** **42 links** — `other` 22 · `web` 7 · `social` 7 · `internal` 3 · `unsubscribe` 2 ·
`asset` 1; hosts include `media-outreach.com` (6), `msig.com.my` (3), `facebook.com` (3), `x.com` (2).
Media: 6 HTML images (3 logo, 3 unknown) — recorded from the HTML, not downloaded (`WEB_FETCH_MODE=off`).
Nothing was `picked`.

**Why:** a complete release with no usable image. Readiness is *article **and** media*; the gallery
could not help because the brand is not in its index. This is the normal “not ready” ending — the reply
stage would ask the sender for media (suppressed for this batch).

---

## 3. OCBC × Hana Bank — checklist 430

**Identity:** message `1a210851f7b4df97`, from Editor MSME. Six attachments: English DOCX (108,823 B),
Malay DOCX (110,936), Chinese DOC (145,408), two ~1.9 MB photos and `image001.png` (242,799).
**Run:** `a02b9620-816a-426d-9e81-7bd0316d8469`.

| Stage | What happened |
|---|---|
| `decide` | Chose the English DOCX (`attachment_2`); confidence 0.95. |
| `load_attachments` | 6 files; two documents yielded text (EN 6,637, BM 7,388). |
| `collect` | 2 candidates: **C1 English 6,630** (14.0), C2 Malay 7,382 (12.0). |
| `extract` | **C1**, `attachment_docx`, 6,630 chars, confidence 0.97. |
| `logo_scan` | EN DOCX: 374×98 **logo** + 685×488 **photo**; BM DOCX: the same pair; CHI DOC: none. `docLogo=true`, `docPhoto=true`, usable logo true. |
| `gallery` | skipped — usable image present. |
| `verify` | match true (`coverage` 1.0); article/pic/logo/logo-in-article/image-in-article all true; score 100; **ready**. |
| `archive` | 6 images, 3 originals. |
| `filter` | **ACCEPT, 88**; substance 0.97, source 0.97, geographic 0.98. |

**Inventory:** 9 links — `web` 4 · `other` 3 · `internal` 2. Media: 8 — attachment photo 2, document
logo 2, document photo 2, attachment logo 1, HTML logo 1. Six of them are on the `picked` shelf.

**Why:** the full case — a document release in three languages, two press photos, a logo, and a clean
subject match. The shorter English text still beat the longer Malay one.

---

## 4. Google Workspace pricing — checklist 431

**Identity:** message `1a20f9c11b41549c`, from **Google Cloud Platform** (`CloudPlatform-noreply@google.com`).
No attachments, no links (`links_json` is empty). **Run:** `1b3e4bee-d71e-4ec8-ba27-ba57df8c65ef`.

| Stage | What happened |
|---|---|
| `decide` | “A Google Cloud service/pricing update … not a press release”; confidence 0.99. |
| `collect` | 0 candidates. |
| `extract` | `uncertain`, 0 chars, `needsHumanFetch=true`. |
| `logo_scan` / `gallery` | nothing; gallery skipped — “no article”. |
| `verify` | no headline, no match, article false → **not ready**. |
| `filter` | skipped. |
| `archive` | `article.md` (empty), 0 images, 0 originals. |

**Inventory:** 0 links, 0 images — the email genuinely carries none.

**Why:** a non-press email is handled without error: it ends as “no article”, not a crash and not a fake
release. Note `checklist.emailType` still reads `press_release` — that column is a *type hint set at
build time*, not a content classifier for emails with no article.

---

## 5. 100 MIYE Gala Dinner — checklist 432

**Identity:** message `1a210944abe6cd7d`, from Editor MSME. One `image.png` (168,535 B — the **same
sha1** as email 1's attachment, the editor's signature image) and a Drive folder with **5 images and no
documents**. **Run:** `4d41ae8e-9f39-46e4-a9d4-a65f46f8f7cb`.

| Stage | What happened |
|---|---|
| `decide` | No document attached (“the only attachment is an image”); chose the Drive folder; confidence 0.78. |
| `drive_fetch` | **0 docs, 5 images**; nothing to read. |
| `collect` | 0 candidates. |
| `extract` | no article — “the body is only a cover note … the Drive items are images only”. |
| `gallery` | skipped — “no article”. |
| `verify` | article false, but **`hasPic=true`** (the Drive images) → **not ready**. |
| `archive` | `article.md` (empty) + 6 images, 0 originals. |

**Inventory:** 23 links — `other` 11 · `web` 8 · `internal` 2 · `drive` 2; media 7 — 5 Drive images, 1
attachment photo, 1 HTML logo. The footer on this forwarded email still points at `asiarecord.com`, so
the `all` inventory records those links too: `scope='all'` is **the email as sent**, not a cleaned
version.

**Why:** a media drop is not an article. `hasPic=true` alone cannot make a row ready, and a Drive folder
with no document gives the extractor nothing to read.

**Update, same day (fix deployed):** this folder keeps its EN/BM/ZH releases as **Google Docs**, and
`fetch_media_kit` was silently skipping Google-native files — so the run saw only the 5 photos. Fixed in
`drive_fetch.py` (export Docs → text, Slides/Sheets → PDF, Drawings → PNG) and `archive.py` (export the
original instead of a raw download). A re-run found the three docs (EN 3,616 chars), chose **C1 English**,
and wrote checklist row **434**: ready, score 95, **ACCEPT 90**, originals = the three exported `.txt`
files. Rows 432/433 stay as the honest history of the failure. Regression:
`tests/test_drive_google_docs.py`.


---

## 6. What the five wrote

| Table | Before | After | Added by this batch |
|---|---:|---:|---|
| `runs` | 370 | **375** | 5 `success` attempts |
| `emails` | 9 | **14** | 5 envelopes |
| `pipeline_results` | 265 | **270** | 5 traces (`assets` → … → `filter`) |
| `checklist` | 255 | **260** | rows 428–432 |
| `email_links` | 1 | **96** | +95 `scope='all'`; `picked` unchanged (1) |
| `email_media` | 6 | **46** | +32 `all`, +8 `picked` |
| `filter_results` | 33 | **35** | 2 ACCEPT (67, 88) |
| `repurpose_exports` / `runs` / `events` | 22 / 21 / 29 | **unchanged** | export suppressed for the batch |

Token total for the five: **48,513** (`deepseek-flash`), about **$0.06**.

## 7. What the batch proves

1. **The current code runs live.** Every trace has `collect` and `assets`; the old 2026-11-10 image
   produced neither.
2. **The inventory works.** `scope='all'` captured 95 links and 32 images, including footer, social,
   unsubscribe and mailto/phone entries; `picked` stayed curated.
3. **Language selection is real.** Two multilingual kits chose the English release over longer Malay
   text (emails 1 and 3).
4. **Media is decided by evidence, not by the AI.** The OCBC logo is a 374×98 image inside the DOCX;
   the document scan found it and the row carries `hasLogoInArticle=true`.
5. **“Not ready” is a normal ending, in three different ways:** no media (MSIG), no article (Google
   notice), media without a document (MIYE).

## 8. State and side effects

- The five emails are **marked read**.
- **No replies** were sent and **no repurpose export** ran for this batch.
- Two articles were accepted (rows 428 and 430) but are not exported; there are **6** accepted-but-not-
  exported articles in total, three of them Meltwater duplicates.
- A first script attempt aborted on an import typo before processing anything; its five empty `runs` rows
  were removed. No other table had rows for it.
- DB backup taken before the batch: `/tmp/opencode/msme-before-5-2026-11-26.sqlite3`.

## 9. Reproduce

```sql
select id, subject, hasArticle, hasPic, hasLogo, subjectScore, readyToFilter, emailType
from checklist where id between 428 and 432;

select run_id, status, error, subject from runs order by created_at desc limit 5;

select message_id, scope, count(*) from email_links
where message_id in ('1a210965d8d76ff2','1a21094c50b5b0e9','1a210851f7b4df97',
                     '1a20f9c11b41549c','1a210944abe6cd7d')
group by 1,2;

select message_id, source, kind, count(*) from email_media
where message_id in ('1a210965d8d76ff2','1a21094c50b5b0e9','1a210851f7b4df97',
                     '1a20f9c11b41549c','1a210944abe6cd7d')
group by 1,2,3;
```

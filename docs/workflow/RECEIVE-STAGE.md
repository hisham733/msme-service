# How the receive stage works — end to end

*Code as of **2026-11-21** (`T-059`/`D48`: source collection lives in `msme/receive/collect.py`).
This is the **single receive reference** for the project (`D49`). Every older receive document was
moved, unchanged, to `delet/old-docs/receive/` on 2026-11-22; do not use those to answer how
receive works today. §5 is worked examples from real runs.*

Receive answers one question for every email: **is there a publishable article in here, with usable
media, and is it safe to hand to the filter?** It reads the email, collects everything the email
points at, lets the AI choose the article, checks the media, and writes a 14-column checklist row.
It never publishes and never writes the website — that is repurpose.

---

## 1. One picture, one email

```mermaid
flowchart LR
    IN["Gmail message<br/>(1 email, unread)"] --> N["Normalize<br/>envelope + links + images"]
    N --> D["Decide (AI)<br/>which attachment / link"]
    D --> C["Collect<br/>attachments · Drive · Box · OneDrive · web · body · asset links"]
    C --> S["Select<br/>rank the candidate texts"]
    S --> X["Extract (AI)<br/>the article, verbatim"]
    X --> M["Media evidence<br/>logo / photo by dimensions"]
    M --> LU{"Library update?<br/>(N-2)"}
    LU -->|yes| OUT1["emailType=library_update<br/>row + return"]
    LU -->|no| G["Gallery (N-1)<br/>only if no usable image"]
    G --> V["Verify (AI #3)<br/>headline · subject match · ready"]
    V --> ROW["14-column checklist row"]
    ROW --> AR["Archive to PC<br/>article.md · images/ · originals/"]
    AR --> SET["Record<br/>inventory · report/speech link · media index"]
    SET --> F{"readyToFilter?"}
    F -->|yes| JEV["Filter (Jev)<br/>in the same run"]
    F -->|no| REPLY["Apology reply to the sender"]
```

Inside receive itself the AI is called **three** times — Decide, Extract and Verify. The filter (Jev)
is a fourth AI call that runs in the same pipeline, but only when the row is ready. The gallery is a
local match with no AI. Everything else is deterministic code.

---

## 2. What starts a run

```mermaid
flowchart TD
    BTN["Dashboard button<br/>POST /api/run"] --> TH["Background thread"]
    POLL["Scheduler poll<br/>ENABLE_AUTO=true, every SCHEDULE_MINUTES (default 5)"] --> Q["Shared receive queue<br/>one worker, deduped by message id"]
    HOOK["Gmail webhook<br/>/webhooks/gmail (OIDC)"] --> Q
    TH --> P["pipeline.process_email(service, email_id)"]
    Q --> P
    LAB["/workflow-lab.html dry run"] --> PM["pipeline.process_model(model, dry_run=True)"]
    PM --> RP["_run_pipeline"]
    P --> RP
    RP --> ROW["row dict"]
    ROW --> SAVE["checklist.save_checklist(row)<br/>dashboard / queue only"]
```

| Starter | Entry | Writes? |
|---|---|---|
| Dashboard "Run" | `dashboard._process_one` → `process_email` | yes |
| Auto-poll (off by default) | `scheduler.poll_and_process` → `receive_queue.process_one` | yes |
| Gmail push | `webhook_gmail` → queue → `receive_queue.process_one` | yes |
| Workflow Lab | `pipeline.process_model(..., dry_run=True)` | **no** (no DB, no archive, no reply) |

Poll and webhook share **one** queue, so the same email is never processed twice. One worker, one email
at a time.

---

## 3. The stages the Workflow page sees

`_run_pipeline` writes a `stages` dict and streams the same entries to the live trace. These are the
**stable stage keys**, in order (a stage is absent when its branch never runs):

| # | Trace key | What it is | Code |
|---:|---|---|---|
| 1 | `normalize` | Gmail → email model (subject, body, attachments, links, body images) | `normalize.py` |
| 2 | `decide` | AI #1: which attachment / which link | `decide.py` |
| 3 | `load_attachments` | every attachment downloaded; PDF/DOCX text extracted | `collect.py` |
| 4 | `drive_fetch` / `google_doc_fetch` / `drive_file_fetch` | Google Drive folder, Google Doc, single Drive file | `collect.py` → `drive_fetch.py` |
| 5 | `box_fetch` / `onedrive_fetch` | Box press kit, OneDrive public share | `collect.py` → `box_fetch.py`, `onedrive_fetch.py` |
| 6 | `web_fetch` | public article/speech pages | `collect.py` → `web_fetch.py` |
| 7 | `body_images` | `<img>` URLs inside the email body | `collect.py` |
| 8 | `asset_link` | "click to download" image links | `collect.py` |
| 9 | `fetch` | summary of the stages above (only if any ran) | `collect.py` |
| 10 | `collect` | ranked candidate pool sent to the AI | `collect.py` |
| 11 | `extract` | AI #2: the article text + evidence | `extract.py` |
| 12 | `logo_scan` | deterministic logo/photo inside attachments and the Drive kit | `extract.classify_doc_images` |
| 13 | `library_update` | N-2: an email that only distributes brand media | `library_update.py` |
| 14 | `gallery` | N-1: borrow a logo from the local gallery | `gallery.py` |
| 15 | `needs_human` | a blocked source that no other candidate rescued | `pipeline.py` |
| 16 | `verify` | AI #3: headline, subject match, media flags, ready | `verify.py` |
| 17 | `tokens` | token usage + model for the three calls | `msme/llm.py` |
| 18 | `ai_error` | an empty AI verdict — **not** "no article" | `pipeline.py` |
| 19 | `archive` | `article.md` + `images/` + `originals/` | `archive.py` |
| 20 | `assets` | the full image inventory (T-058) | `asset_collect.py` |
| 21 | `report` | report / government-summary link + media index (N-3/N-4) | `report_link.py`, `gov_summary.py`, `media_index.py` |
| 22 | `filter` | Jev, only when `readyToFilter=true` | `filtering/filter.py` |
| 23 | `reply` | apology + what to resend, only when not ready | `reply.py` |

---

## 4. Stage by stage

### 4.1 Normalize — read the envelope

`normalize.build_email_model` turns one Gmail message into a dict every later stage reads:

| Field | Used for |
|---|---|
| `subject`, `from`, `fromName`, `fromEmail`, `date` | headers, the row, the reply, subject matching |
| `bodyText`, `cleanBody`, `bodyHtml` | the AI prompts and the article fallback |
| `attachments[]` (`filename`, `mimeType`, `size`, `attachmentId`) | decide + download |
| `linksFound[]` | the **link guard** — no link is followed unless it was literally in the email |
| `linkTexts{}` | anchor text helps the web probe tell a release from a footer link |
| `bodyImageUrls[]` | `<img src>` candidates |
| `cidMap{}`, `inlineImages{}` | images embedded in the email body (T-058) |

Normalize also **unwraps tracking links** (Mailjet, SendGrid) and follows up to **8 short redirects**
so a branded `bit.ly` link reveals the Drive folder behind it.

Immediately after normalize — before any AI — the **full inventory** is saved (T-058):

```mermaid
flowchart LR
    M["email model"] --> CL["normalize.collect_links(model)"]
    M --> CI["normalize.collect_images(model)"]
    CL --> EL[("email_links<br/>scope='all'")]
    CI --> EM[("email_image<br/>scope='all'")]
    EL -.->|"email_links picked"| PUB["repurpose / editor"]
    EM -.->|"all stored rows"| PUB
```

So even a run that later fails (`needs_human`, `ai_error`) keeps a complete record of every link and
image the email contained.

### 4.2 Decide — AI #1: where is the release?

The model sees the subject, sender, cleaned body, attachment **names/types/sizes** and the links. It
never sees file contents. It answers:

| Output | Meaning |
|---|---|
| `chosenFileName` / `chosenAttachmentKey` | the attachment most likely to be the release (English preferred) |
| `chosenDocType` | `pdf`, `docx`, `image`, `none` … |
| `isEnglish` | language hint |
| `imagesAvailable` | attachments or a media kit contain media |
| `linkToFetch` | a Drive / OneDrive / Box / web link worth following |
| `confidence`, `reason` | for the trace and the dashboard |

**Link guard:** `linkToFetch` is trusted only if `normalize` also saw that link (or its resolution) in
the email. A hallucinated URL is ignored.

### 4.3 Collect — the station (`msme/receive/collect.py`)

This is the part that was lifted out of the pipeline (`T-059`/`D48`). It runs the sources in a fixed
order, adds every text it finds to one candidate pool, and returns one `Collection` object.

```mermaid
flowchart TD
    START["email model + decision"] --> ATT["1. Attachments<br/>download ALL, extract PDF/DOCX text"]
    ATT --> EMB["2. Doc-embedded images<br/>every attachment/Drive/Box DOCX/PDF"]
    EMB --> DF{"Drive folder link?<br/>trusted"}
    DF -->|yes| KIT["3. Drive media kit<br/>docs + images + originals"]
    DF -->|no| GD
    KIT --> GD{"Google Doc link?"}
    GD -->|yes| GDF["4. Google Doc<br/>export text"]
    GD -->|no| DFL
    GDF --> DFL{"Drive FILE link?<br/>(/file/d/…)"}
    DFL -->|yes| FF["5. Drive file<br/>PDF/DOCX text, or image"]
    DFL -->|no| BOX
    FF --> BOX{"Box link?"}
    BOX -->|yes| BX["6. Box press kit"]
    BOX -->|no| OD
    BX --> OD{"OneDrive link?"}
    OD -->|yes| ODX["7. OneDrive kit"]
    OD -->|no| WEB
    ODX --> WEB{"web links allowed?<br/>WEB_FETCH_MODE ≠ off"}
    WEB -->|yes| WF["8. Public article / speech pages"]
    WEB -->|no| BODY
    WF --> BODY["9. Images inside the email body<br/>photos and logos"]
    BODY --> AST["10. Direct asset links<br/>(download PNG/logo)"]
    AST --> RANK["Rank candidates<br/>keep top 4 (+ the chosen text)"]
    RANK --> OUT["Collection"]
```

A Drive folder link that arrives as `/file/d/<id>` but is actually a folder is retried as a **kit**
(MATRADE case). A Drive image link is **media**, never the article source.

`WEB_FETCH_MODE=off` skips steps 8 and 10 (linked web pages and direct asset links); step 9 (email
body images) always runs because those images are part of the email (D53). `known` only fetches a
known publisher list; `probe` (the default) tries the promising links it finds.

**What each source can contribute**

| Source | Text → candidate | Images | Notes |
|---|---|---|---|
| Attachments | yes (PDF/DOCX/DOC) | yes (`images/`, originals) | every attachment is loaded, not only the chosen one (D24) |
| Doc-embedded | — | stored in `images/` + article flags | all images, capped by `MAX_DOC_IMAGES` |
| Drive media kit | yes, every doc — **Google-native Docs/Slides/Sheets are exported** (D23) | yes | higher-res photos beat attachments |
| Google Doc | yes (export) | — | D23 |
| Drive file | yes | image links count as media | view-only → `needs_human` |
| Box | yes | yes | public shared folder only |
| OneDrive | yes | yes | public share |
| Web page | yes | photos; publisher logos flagged | never `hasLogo` for a publisher logo |
| Body `<img>` + inline `cid:` | — | photos + logos | all real images within `MAX_BODY_IMAGES`; always collected, even at `off` (D53); inline `cid:` stored (D56) |
| Asset link | — | photos + logos | only a response that **is** an image; gated by `WEB_FETCH_MODE` |

**Placement (D54).** Every stored image and link carries `place_*` columns in `email_image` /
`email_links`: occurrence order, vertical zone (`header`/`top`/`middle`/`bottom`/`footer`),
alignment (`left`/`center`/`right`/`flow`), container (`body`, `table rXcY`, `list item`, `header`,
`footer`, `signature`, `linked …`, `attachment …`, `document …`), nearest heading, nearby/caption
text and a confidence. Parsed by `msme/receive/placement.py`; database only.

**Caps and limits** (from `msme/config.py`)

| Limit | Value |
|---|---|
| PDF text | first 30 pages / 150,000 chars |
| Doc images | 10 kept, 25 examined |
| Drive file | 60 MB |
| Box | 25 MB, 40 items |
| OneDrive | 60 MB, 40 items, 15 images |
| Web page / image | 5 MB / 8 MB, 10 images |
| Body image | 8 MB max, 512 B min, logo needs ≥ 200 px |
| Asset link | 15 MB, 2 links |
| **Per email budget** | **300 MB / 180 s** (`MAX_MEDIA_BYTES_PER_EMAIL`, `MAX_MEDIA_SECONDS_PER_EMAIL`) |
| Candidate pool sent to AI | top 4 |

**D56 invariant.** Every image extracted into `all_emails/<subject>/images/` gets one
`email_image` row (`path`, `size`, `sha1`, dims, source, placement), and every row points to a real
file. Media `picked` is retired; repurpose copies the `images/` folder. `tools/reconcile_email_media.py`
repairs existing folders.

### 4.4 Select — rank, do not decide

Every text is scored deterministically (`candidate_score`): source trust, release phrases
("for immediate release", "siaran akhbar"…), length, and overlap with the subject. The top
`COLLECT_CANDIDATE_TOP_N` (4) are labelled `C1..C4` for the AI; the attachment text is always kept even
if it did not make the top. **No source priority chooses the article** — that is Extract's job (D24).

### 4.5 Extract — AI #2: the article itself

The AI sees the email plus `C1..C4` and returns:

| Output | Meaning |
|---|---|
| `bodyText` | the verbatim article text |
| `chosenCandidate` | `C1`…`C4` or `email_body` |
| `articleSource` | where it came from |
| `evidence`, `confidence` | why it chose that text |
| `hasLogoInArticle`, `hasImageInArticle` | a **guess** — trusted only when real text was retrieved |
| `needsHumanFetch` | a source must be fixed first |

Fallbacks: if the AI returns no text but a candidate exists, the chosen candidate's text is used; then
the attachment text. If the body or another candidate supplied the article, a previously blocked
source loses its `needs_human` flag.

### 4.6 Media evidence — dimensions, never bytes

`extract.classify_doc_images` reads the real image dimensions:

```mermaid
flowchart TD
    IMG["image bytes"] --> DIM["read width × height"]
    DIM --> H{"header / ledger position?"}
    H -->|yes| LOGO["logo"]
    H -->|no| SM{"max side ≤ 300 px?"}
    SM -->|yes| LOGO
    SM -->|no| WIDE{"min side ≤ 150 px,<br/>or aspect ≥ 3:1?"}
    WIDE -->|yes| LOGO["logo (banner strip)"]
    WIDE -->|no| BIG{"max side ≥ 500 px?"}
    BIG -->|yes| PHOTO["photo"]
    BIG -->|no| UNK["unknown"]
```

This is what makes an 8.6 KB 250×87 logo count as a logo while a 1×1 tracker never does (D24). The
same rule applies to body images and asset links.

### 4.7 N-2 Library update — an email that is only media

Before verify, the pipeline asks: **does this email contain no article, but brand media?**

```mermaid
flowchart TD
    A["article text ≥ 400 chars?"] -->|yes| NOT["not a library update"]
    A -->|no| B["any candidate ≥ 400 chars?"]
    B -->|yes| NOT
    B -->|no| C["negative phrase?<br/>'for immediate release', 'press release'…"]
    C -->|yes| NOT
    C -->|no| D["positive phrase?<br/>'new logo', 'building photographs', 'facade'…"]
    D -->|no| NOT
    D -->|yes| HIT["library_update:<br/>store to data/gallery/updates/<br/>auto-promote a logo only under decision C"]
    HIT --> ROW["emailType=library_update<br/>hasArticle=false<br/>skip verify · filter · reply · archive"]
```

### 4.8 N-1 Gallery — borrow a logo when the email has none

Runs only when there **is** an article and **no usable image** (`GALLERY_ENABLED`).

| Tier | Signal | Score |
|---:|---|---|
| 1 | sender domain registered for the brand | 100 |
| 2 | exact brand alias in the subject | 95 |
| 3 | exact alias in the sender display name | 90 |
| 4 | exact alias in a filename **and** the body | 85 |
| 5 | alias in the first 600 chars **and** ≥ 2× in the body (any sender) | 80 |
| 6 | fuzzy alias in subject / sender name | ratio × 100 |
| 7 | top two brands too close | **miss (ambiguous)** |

"Usable" (option B) means vector **or** at least 200 px on its long side — a 40×20 icon is a factual
logo but must not stop the gallery from helping.

### 4.9 Verify — AI #3, then deterministic corrections

The AI returns headline, subject match/score, the media flags and `readyToFilter`. The pipeline then
**overrides** it where the code has harder evidence:

- subject match by exact text or ≥ 60 % key-token coverage (D10) → at least 85 / 70–95;
- a logo/photo found inside the document → `hasLogoInArticle` / `hasImageInArticle` = true;
- readiness is **recomputed**, not trusted from the AI:

```mermaid
flowchart LR
    A["hasArticle"] --> AND
    B["hasPic OR hasUsableLogo<br/>OR docPhoto<br/>OR hasLogoInArticle<br/>OR hasImageInArticle"] --> AND
    C["subjectScore > 60"] --> AND
    AND{"AND"} -->|true| READY["readyToFilter = true"]
    AND -->|false| NOTREADY["readyToFilter = false<br/>→ reply explains what is missing"]
```

The row also carries `hasUsableLogo` (N-1 option B) which is **not** one of the 14 columns but decides
whether the gallery may run and what the reply asks for.

### 4.10 Settle — row, archive, record, hand off

```mermaid
sequenceDiagram
    participant P as Pipeline
    participant FS as Local archive
    participant DB as SQLite
    participant J as Jev (filter)
    participant R as Reply

    P->>FS: archive_email(article.md, images/, originals/)
    P->>DB: save_email_image_index(scope='all')
    P->>J: judge(article) — only if ready and auto-filter is on
    Note over P: build the 14-column row (+ _filter, _media, _link)
    P->>DB: save_pipeline_result(run_id, stages, row)
    alt readyToFilter = false
        P->>R: send_reply_for_row(row)
        R->>DB: mark_reply_sent()
    end
    P-->>DB: row returned → checklist.save_checklist(row)
    Note over DB: checklist row · attach_assets_to_checklist ·<br/>save_email_link (picked) · save_email_image_index (all) · save_filter_result ·<br/>repurpose export when ACCEPT
    P->>DB: log_run_end(success | needs_human | ai_error)
```

Archive layout:

```text
emails/
└── MALAYSIAS-EXPORTS-RISE-31.4-PERCENT/
    ├── MALAYSIAS-EXPORTS-RISE-31.4-PERCENT.md   ← the article
    ├── images/
    │   ├── hero.jpg
    │   └── bodylogo-2.png
    └── originals/
        └── EN_RELEASE.docx
```

The folder name is the subject minus `Fwd:` / `[PRESS RELEASE]`; duplicates get `_1`, `_2`
(`archive_layout.py`).

---

## 5. Worked examples — five real emails

*Recorded from `data/msme.sqlite3` (`pipeline_results` + `checklist`) on 2026-11-21. Subjects are
shortened, run ids truncated, and no email body is reproduced — only the facts receive acted on.
The runs predate the `T-059` split; the stage names and their order are unchanged, which is exactly
what that refactor promised. `WEB_FETCH_MODE` is shown per example because it decides whether the
web, body-image and asset-link stages run at all (it is **off** in the current settings). The
seven-email walkthroughs that preceded this page are archived with the rest of the old set.*

### 5.0 Same route, different shape

Every email walks the same stages. What changes is which branch of the collection ladder has anything
to fetch.

```mermaid
flowchart TD
    S["one email"] --> Q1{"a document attachment?"}
    Q1 -->|"yes"| Q2{"also a cloud link?"}
    Q2 -->|"yes"| A1["attachment + kit merged<br/>GOODDAY"]
    Q2 -->|"no"| A0["attachment text<br/>(the common case)"]
    Q1 -->|"no"| Q3{"a cloud link?"}
    Q3 -->|"yes"| A2["Drive kit<br/>MATRADE"]
    Q3 -->|"no"| Q4{"a public page?"}
    Q4 -->|"yes"| A3["web page + body images<br/>BigSeller"]
    Q4 -->|"no"| Q5{"release text in the body?"}
    Q5 -->|"no"| A4["brand media only<br/>BPMB — library update"]
    Q5 -->|"yes"| A5["body article<br/>Xendit / TradingPlatforms"]
    A1 --> OUT["rank · extract · media · verify"]
    A0 --> OUT
    A2 --> OUT
    A3 --> OUT
    A5 --> OUT
    A4 --> STOP["N-2 row + return"]
```

### 5.1 GOODDAY KIDSTART — an attachment plus a multilingual Drive kit

**Run** `f076fe4a` · **row** 425 · **2026-11-11** · `WEB_FETCH_MODE=off`

**Shape:** the editor forwarded the release with a PDF and two JPGs attached, and the email also
linked a Google Drive folder holding the English, Malay and Chinese PDFs plus four images.

| Stage | What happened |
|---|---|
| `decide` | Chose the English PDF **and** the Drive folder; confidence 0.95 — “the PDF is the substantive English press release … the email explicitly points to a Google Drive folder”. |
| `load_attachments` | 3 files, 0 failures. |
| `drive_fetch` | 3 docs — EN 6,942 chars, BM 7,638, ZH 3,354 — plus 4 images; the EN doc was picked as the kit release. |
| `web_fetch` / `body_images` / `asset_link` | skipped (`WEB_FETCH_MODE=off`). |
| `collect` | 3 candidates: **C1** `attachment_pdf` 6,937 chars (score 14.0), **C2** `drive_link` BM 7,633 (9.0), **C3** `drive_link` ZH 3,348 (5.67). |
| `extract` | **C1**, `attachment_pdf`, 5,445 chars, confidence 0.95. |
| `logo_scan` | `docLogo=true`, `docPhoto=true`; no standalone logo file. |
| `gallery` | skipped — “usable image present”. |
| `verify` | match true / 100; article, pic and image-in-article true; logo and logo-in-article false; **ready**. |

**Row 425:** `hasArticle=true · hasPic=true · hasLogo=false · hasLogoInArticle=false · hasImageInArticle=true · subjectScore=100 · readyToFilter=true · emailType=press_release`.

**What it teaches:** the Malay text was longer (7,633 vs 6,937) and still lost to C1 — the ranking
prefers the source that reads like a release and overlaps the subject, and the AI confirmed it. A
Drive folder is merged even when a document is attached: it is richer media, not a replacement.

### 5.2 MATRADE FOODEXPO QAZAQSTAN — a logo attachment, the release in a Drive folder

**Run** `b9057d04` · **row** 415 · **2026-11-07** · `WEB_FETCH_MODE=off`

**Shape:** the only attachment was the MATRADE logo PNG; the actual release was inside a linked Google
Drive folder.

| Stage | What happened |
|---|---|
| `decide` | No document — “the sole attachment is only the MATRADE logo image” — so it chose the Drive folder; confidence 0.72. |
| `load_attachments` | 1 file (the logo PNG), 0 failures. |
| `drive_fetch` | 1 DOCX (6,022 chars) + 3 images; a 2,776×524 image at `location: header` was classified as a **logo**. |
| `collect` | 1 candidate: `drive_link`, 6,019 chars, score 13.0. |
| `extract` | **C1**, `drive_link`, 6,019 chars, confidence 0.97. |
| `logo_scan` | `docLogo=true` (the header image), `docPhoto=false`, plus a standalone `attachmentlogo-1.png`. |
| `verify` | match true / 100; article, pic, logo and logo-in-article true; image-in-article false; **ready**. |

**Row 415:** `hasArticle=true · hasPic=true · hasLogo=true · hasLogoInArticle=true · hasImageInArticle=false · subjectScore=100 · readyToFilter=true`.

**What it teaches:** an attached file is not automatically “the release” — here it was only a logo.
The header image counts as a logo because of its **position**, not its size, which is why the
deterministic scan can override a text-only AI.

### 5.3 BigSeller 11.11 — no attachment, the release on a public page

**Run** `d179daf9` · **row** 400 · **2026-10-28** · `WEB_FETCH_MODE=probe`

**Shape:** a cover note plus one body photo, and a link to a press-release page. The clickable links
in the email were wrapped in SendGrid trackers, so the destination had to be decoded first.

| Stage | What happened |
|---|---|
| `decide` | No attachments; chose the `vritimes.com` link, noting the SendGrid URLs were tracking redirects. |
| `web_fetch` | probe: 2 links tried → the release page (3,261 chars, 4 images) and a Shopee ads FAQ (6,297 chars, 1 image); 5 web images stored. |
| `body_images` | 1 photo (`bodyphoto-1.jpg`). |
| `collect` | 2 candidates: **C1** web release 3,261 (score 10.63), **C2** Shopee page 6,297 (4.0). |
| `extract` | **C1**, `web_link`, 3,261 chars. |
| `verify` | match true / 100; article true, pic true (body + web images), logo false; **ready**. |

**Row 400:** `hasArticle=true · hasPic=true · hasLogo=false · subjectScore=100 · readyToFilter=true`.

**What it teaches:** the longer page (6,297 chars) is not the article — it scored 4.0 against the
release's 10.63. `hasPic` was satisfied by the body photo and the web images, so no gallery was
needed.

### 5.4 BPMB — no article at all, brand media only (N-2)

**Run** `3a39eb39` · **row** 419 · **2026-11-07** · `WEB_FETCH_MODE=off`

**Shape:** six image attachments — official logos and building photographs — with no release text and
no article link.

| Stage | What happened |
|---|---|
| `decide` | No article and no link: “only distributes official logos and building photographs”, confidence 0.95. |
| `load_attachments` | 6 image files. |
| `collect` / `extract` | **0 candidates**; `bodyTextLen=0`, `chosenCandidate=none`. |
| `logo_scan` | nothing inside a document — there is no document. |
| `library_update` | brand **BPMB**, confidence high; stored under `2026-11-07_bpmb`. Two logos **promoted** (`BPMB Group Logo.png` 1,545×1,240 and `Logo Kumpulan BPMB.png` 4,000×2,251); the 1,071×418 `image001.png` and the 3,000×2,248 building photo were kept but **not promoted** (`not-a-logo`). |
| ends | no verify, no archive, no reply, no filter — the row is built inline and returned. |

**Row 419:** `hasArticle=false · hasPic=true · hasLogo=true · subjectScore=0 · readyToFilter=false · emailType=library_update · articleFile=""`.

**What it teaches:** “no article” is not a failure. N-2 recognises a useful media drop, stores it,
promotes only real logos (decision C), and does **not** send a “we need an article” reply to the
editor.

### 5.5 Two body-only emails — the gallery decides (N-1)

**Runs** `179232c6` (row 418, 2026-11-07) and `0975e823` (row 424, 2026-11-11) ·
`WEB_FETCH_MODE=off` for both

Same shape — no attachment, no cloud link, the release text pasted straight into the body, no media.
Opposite endings.

| | **Xendit — cart abandonment** | **TradingPlatforms — layoffs report** |
|---|---|---|
| `decide` | Body is the release; a report landing page, no kit (confidence 0.82) | A research report/pitch, not a release (confidence 0.93) |
| `extract` | `email_body`, 6,890 chars, confidence 0.98 | `email_body`, 6,329 chars, confidence 0.68 |
| `gallery` | **hit** — Xendit, tier 5 | **miss** — “no alias matched” |
| `verify` | article true; pic false; **logo true**; 86 | article true; pic false; **logo false**; 100 |
| Row | `readyToFilter=true` | `readyToFilter=false` — “no media files or embedded images” |
| Next | handed to the filter | not ready; no filter judgement |

**What it teaches:** readiness is **article AND at least one usable media asset AND subject score >
60**. Xendit's 86 was enough because the gallery supplied a usable logo (tier 5: the brand alias in
the first 600 chars and at least twice in the body). The layoffs report scored 100 on the subject and
was still not ready, because no photo or logo existed anywhere. A high subject score is not a quality
score.

### 5.6 What the five prove

1. **Collect, then select.** The release wins on language and subject overlap, not length (GOODDAY's

   BM text, BigSeller's Shopee page).
2. **A cloud folder is a media kit.** It is merged with attachments and is not “the attached file”

   (GOODDAY), and a logo attachment does not make the email an article (MATRADE).
3. **Media is decided by dimensions and position, not bytes.** The MATRADE header image counts as a

   logo; BPMB's 4,000-px logo and 3,000-px building photo are split correctly.
4. **N-1 and N-2 are real endings.** The gallery can rescue a body-only email (Xendit); a media-only

   email is stored and promoted without a reply (BPMB).
5. **“Not ready” is normal.** An article with no usable media goes to the reply path (TradingPlatforms)

   — the run is still a success, and the row explains what is missing.

---

## 6. How a run can end

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Success: article + ready
    Running --> Success: article + not ready (reply sent)
    Running --> LibraryUpdate: only brand media (N-2)
    Running --> NeedsHuman: a source is blocked and nothing else has the article
    Running --> AIError: AI returned no verdict
    Running --> Error: unexpected exception

    Success --> Filtering: readyToFilter=true and ENABLE_AUTO_FILTER
    Filtering --> [*]
    LibraryUpdate --> [*]
    NeedsHuman --> [*]
    AIError --> [*]
    Error --> [*]
```

| Ending | `runs.status` | Checklist row? | Reply? | Filter? |
|---|---|---|---|---|
| Article, ready | `success` | yes | no | yes (same run) |
| Article, not ready | `success` | yes | yes (if enabled) | no |
| Library update | `success` | yes (`emailType=library_update`) | **no** | no |
| Blocked source, no article | `needs_human` | yes (`hasArticle=false`, reason) | yes | no |
| AI returned nothing | `ai_error` | **no row** | **never** | no |
| Crash | `error` | maybe no | no | no |

An empty AI answer is deliberately treated as an **outage**, not as "no article": a rejection email is
never sent to the sender because DeepSeek was down, and the run is marked `ai_error` so it can be rerun.

---

## 7. What gets written DB

```mermaid
erDiagram
    emails ||--o{ runs : "one per attempt"
    emails ||--o{ email_links : "message_id"
    emails ||--o{ email_image : "message_id"
    runs ||--o{ pipeline_results : "run_id"
    checklist ||--o{ filter_results : "checklist_id"
    checklist ||--o{ email_links : "checklist_id"
    checklist ||--o{ email_image : "checklist_id"
    checklist {
        int id PK
        text subject
        text articleFile
        text hasArticle
        text hasPic
        text hasLogo
        text hasLogoInArticle
        text hasImageInArticle
        text subjectMatch
        text subjectScore
        text readyToFilter
        text emailType
    }
    email_links {
        text message_id
        text scope "picked | all"
        text link_type
        text role
        text raw_url
        text final_url
    }
    email_image {
        text message_id
        text scope "picked | all"
        text source
        text path
        text kind "logo | photo"
        int usable
        int chosen
    }
```

| Store | Written by | Purpose |
|---|---|---|
| `checklist` | `checklist.save_checklist` (dashboard/queue) | the 14-column row the pages and reports read |
| `runs` | `db.log_run_start` / `log_run_end` | one row per attempt, status + error |
| `pipeline_results` | `db.save_pipeline_result` | the stage trace, every exit (`success`, `needs_human`, `ai_error`) |
| `email_links` (scope `all`) | `db.save_email_link_index` at normalize | full link inventory (T-058) |
| `email_image` (scope `all`) | `db.save_email_image_index` at the asset stage | full image inventory (T-058) |
| `email_links` (scope `picked`) | `checklist.save_checklist` | chosen report/speech link |
| `email_image` (scope `all`) | pipeline `save_email_image_index` | stored images (D56) |
| `filter_results` | filter in the same run | linked to the checklist row |
| `runs` / reply mark | `reply.send_reply_for_row` → `mark_reply_sent` | stops duplicate apologies |

The **14 columns** (order is the contract with CSV/report readers):
`subject`, `threadId`, `date`, `folderId`, `folderUrl`, `articleFile`, `hasArticle`, `hasPic`,
`hasLogo`, `hasLogoInArticle`, `hasImageInArticle`, `subjectMatch`, `subjectScore`, `readyToFilter`.
Everything else travels beside them: `_runId`, `_status`, `_needs_human_reason`, `_media`, `_link`,
`_filter`, plus `hasUsableLogo`, `emailType` and `replySent`.

---

## 8. Failure rules in one table

| Situation | What receive does | Why |
|---|---|---|
| One attachment fails to download | records it in `load_attachments.failures`, continues | one bad file must not lose the email |
| Drive file is view-only | `needs_human` with the owner's reason | pretending the cover note is an article is worse |
| Drive folder is empty | `needs_human` | nothing to publish |
| Linked image, not a document | counts as media, keeps the body article | a photo is not a source |
| Web page blocked / bot wall | recorded as `not article`, continues | other sources may still work |
| Body/other candidate has the text | the blocked source is **cleared** | don't punish a run that succeeded by another route |
| AI returns 0 tokens / empty JSON | `ai_error`, no row, no reply, inventory kept | provider outage ≠ "no article" |
| Email has no article at all | row with `hasArticle=false` + reply asking for it | the sender gets actionable feedback |
| Email only distributes logos/photos | `library_update`, no reply | it is useful, just not an article |
| Gallery match is ambiguous | `miss (ambiguous)`, continue | never borrow the wrong brand |

---

## 9. How to watch a run

| Where | What you see |
|---|---|
| `GET /workflow.html` | the live flow; recent runs with their stage detail |
| `GET /workflow-lab.html` | the same stages explained per stage + a dry run |
| `GET /logs.html` | run log (`runs`), status, error |
| `GET /checklist.html` | the 14-column rows |
| `GET /editor.html` | every email and why it passed/failed |
| `GET /api/run-status?run_id=…` | `running` / `success` / `needs_human` / `error` |

Useful SQL (read-only):

```sql
-- the last stage trace of one email
SELECT status, stages FROM pipeline_results
WHERE email_id = '1a0e...' ORDER BY id DESC LIMIT 1;

-- every link/image the email carried, including rejected ones
SELECT link_type, role, raw_url FROM email_links
WHERE message_id = '1a0e...' AND scope = 'all';
SELECT source, kind, usable, chosen FROM email_image
WHERE message_id = '1a0e...' AND scope = 'all';

-- why a run was not ready
SELECT hasArticle, hasPic, hasLogo, readyToFilter, subjectScore
FROM checklist WHERE message_id = '1a0e...';
```

---

## 10. Which file does what

```text
msme/receive/
├── gmail.py            list / fetch / parse the message, download attachments
├── normalize.py        envelope, body, links, body images, inventory collectors
├── decide.py           AI #1 — which attachment / link
├── collect.py          THE COLLECTION STATION (T-059): every source + candidate ranking
│                       (attachments, doc photos, Drive kit/file/Doc, Box, OneDrive, web,
│                        body images, asset links → Collection)
├── extract.py          AI #2, PDF/DOCX text, doc-image classification
├── library_update.py   N-2 classifier + storage
├── gallery.py          N-1 matcher (local, no AI)
├── verify.py           AI #3 verdict (+ deterministic finalize rules)
├── asset_collect.py    T-058 inventory rows from everything above
├── archive.py          article.md + images/ + originals/
├── archive_layout.py   folder naming and dedupe
├── report_link.py      N-3 report link
├── gov_summary.py      N-4 government summary
├── media_index.py      image index for repurpose (incl. gallery fallback)
├── reply.py            the "please resend" email
├── checklist.py        the 14-column row → SQLite (+ asset attach, filter link)
├── pipeline.py         ORCHESTRATOR: stage order, trace, row, exits
├── receive_queue.py    shared queue (webhook + poll), one worker
├── scheduler.py        optional poll (off by default)
├── webhook_gmail.py    OIDC webhook → queue
├── dashboard.py        pages + the run API
└── workflow_lab.py     the interactive stage pages
```

`pipeline.py` is now **1,074 lines** and `collect.py` **971**; before T-059 the pipeline alone was
1,843 lines and one function held 1,350 of them.

---

## 11. Why it looks like this (recent decisions)

| Decision | Rule it fixed |
|---|---|
| `D24` | collect **all** sources first, then let the AI select — never choose by source priority |
| `D28` | public web probe with `WEB_FETCH_MODE=off/known/probe`; publisher logos never count |
| `D43` (N-1) | gallery ladder + "usable" logo = vector or ≥ 200 px; ambiguity is a miss |
| `D44` (N-2) | media-only email = `library_update`, not "no article" |
| `D45` (N-3/N-4) | report/speech link and media index recorded for repurpose |
| `T-058` | every link and image stored (`scope='all'`), publish path unchanged |
| `T-059`/`D48` | one collection station; the pipeline orchestrates, it no longer fetches |

Still parked and outside receive: the duplicate route sets in `msme/legacy/main.py` (`T-006`) and the two
archive stores `emails/` vs `all_emails/` (`T-007`).

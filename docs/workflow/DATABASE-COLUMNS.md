# Database columns and values — what each one means

*A plain-language dictionary for the tables the service writes. The schema itself is rendered in
`database-schema.svg/.png/.dot`; the write path and joins are in `DATABASE.md`. This page answers
“what does this column mean, and what do its values mean?” with examples.*

Conventions used below:

- **NULL / empty** means “not applicable or not recorded”, not an error. Rows processed before
  `D54` have `place_* = NULL`.
- **Booleans are `0`/`1`** (SQLite has no boolean type).
- **Timestamps are UTC** ISO strings (`2026-11-27T02:52:57+00:00`).
- **`message_id` = Gmail message id**; **`checklist.id` = the article id** used by filter/repurpose.
- **`D57`** removed `dims_source`, `location`, `is_tracking`, `is_signature`, `is_inline`; `role` is
  now `selection_role`. `cid` stays for inline traceback. See `EMAIL-IMAGE.md`.
- **`D59`** removed `email_links.url`, `anchor`, `is_primary`; `role` → `link_role`, `path` →
  `url_path`; plain email/phone rows get placement. See `EMAIL-LINKS.md`.
- **`D60`** adds `email_file` for archived non-image originals (PDF/DOCX/TXT/MD), new runs only.
  See `EMAIL-FILES.md`.
- **`scope`**: `email_links` has `all` (every occurrence) and `picked` (the chosen report/speech);
  `email_image` has **one stored set** (`all`, D56) — every row points to a real file. Media
  `picked` was retired.

## Which table for which question

| Question | Table |
|---|---|
| What did the pipeline decide for this email? | `checklist` |
| Every stored image and where it sits | `email_image` (always `scope='all'`) |
| The images repurpose receives | the archive `all_emails/<subject>/images/` folder |
| The attached documents (PDF/DOCX/TXT/MD) | `email_file` (new runs only, `D60`) |
| Is the folder and table in sync | `D56` invariant: files == distinct `email_image.path` |
| Every link in the email and where it sits | `email_links` where `scope='all'` |
| The chosen report/speech link | `email_links` where `scope='picked'` |
| What happened inside one run (stage trace) | `pipeline_results` |
| Did the run finish, and with what error | `runs` |
| Editorial verdict | `filter_results` |
| Was the article exported for publishing | `repurpose_exports` |
| The partner-handoff image-selection decision | `images` |

---

## 1. `email_image` — one row per image occurrence

| Column | Type | Meaning | Example |
|---|---|---|---|
| `id` | INTEGER PK | row id | `118` |
| `message_id` | TEXT | Gmail message id (joins `checklist`/`emails`) | `1a21a626ed827dc9` |
| `checklist_id` | INTEGER | `checklist.id` this row was attached to (NULL until saved) | `440` |
| `name` | TEXT | file name or occurrence label | `bodyphoto-1.png`, `word/media/image1.png` |
| `kind` | TEXT | what the image looks like | `photo` |
| `source` | TEXT | where the image came from | `body` |
| `selection_role` | TEXT | its role in the media set | `candidate` |
| `path` | TEXT | archived file location on disk (or a bare name if not stored) | `/app/all_emails/…/images/bodyphoto-1.png` |
| `width` | INTEGER | pixel width | `904` |
| `height` | INTEGER | pixel height | `388` |
| **`size`** | INTEGER | **file size in bytes** (`0` = not stored). Renamed from `bytes` in `D55` | `110336` |
| `sha1` | TEXT | SHA-1 of the bytes (dedupe / identity) | `fddb7513a48a…` |
| `usable` | 0/1 | passes the publish floor: vector **or** max side ≥ 200 px | `1` |
| `chosen` | 0/1 | the N-1 gallery fallback picked it | `0` |
| `created_at` | TEXT | when the row was written (UTC) | `2026-11-27T02:52:57+00:00` |
| `scope` | TEXT | always `all` for media (the stored set; `picked` retired, D56) | `all` |
| `src` | TEXT | original URL when known; can be empty after reconciliation | `https://imagedelivery.net/…/public` |
| `mime` | TEXT | MIME type when known | `image/jpeg` |
| `cid` | TEXT | Content-ID for inline images | `ii_1a21a63531fc1e161661` |
| `reason` | TEXT | why it is not a normal candidate | `""` |
| `alt` | TEXT | HTML `alt` text | `Kobe Beef image` |
| `title` | TEXT | HTML `title` | `""` |
| `place_index` | INTEGER | occurrence order in the body (`0`/NULL = not in body) | `2` |
| `place_total` | INTEGER | total in-body image occurrences | `4` |
| `place_ratio` | REAL | vertical position: 0.0 top → 1.0 bottom | `0.2952` |
| `place_zone` | TEXT | vertical zone (dictionary below) | `top` |
| `place_align` | TEXT | horizontal alignment | `left` |
| `place_container` | TEXT | structural container | `table r1c1` |
| `place_section` | TEXT | nearest preceding heading | `Dining options` |
| `place_near_text` | TEXT | caption / surrounding text | `Teppanyaki IZUMIZAKI` |
| `place_confidence` | TEXT | how literal to read the position | `high` |

### `email_image.source` — where the image came from

| Value | Means | Typical row |
|---|---|---|
| `attachment` | a file attached to the email, stored in `images/` | `image.png`, 719679 bytes |
| `email_attachment` | legacy label for an attachment logo row (old runs) | `attachmentlogo-1.png` |
| `html_img` | an inline `cid:` image stored from the HTML part | `inline-ii_1a21…png` |
| `body` | an HTML body image that was downloaded and stored (incl. inline `cid:`) | `bodyphoto-1.png`, 110336 bytes |
| `doc_embed` | an image extracted from any PDF/DOCX (attached, Drive, OneDrive or Box) | `doc-NR_Q3_2026-docphoto-1.png` |
| `drive` | an image from a linked Google Drive folder/file | `Photo 1.jpg` |
| `onedrive` | an image from a linked OneDrive share | `hero.jpg` |
| `box` | an image from a linked Box press kit | `hero.jpg` |
| `web` | an image from a **linked public web page** | `webphoto-9.jpg` |
| `asset_link` | a direct “click to download” image link | `assetlogo-1.png` |
| `gallery` | the local N-1 logo fallback (not in the email) | `xendit_….png`, `chosen=1` |
| `archive` | an unknown source recovered by the reconciliation tool | a file with no name pattern |

Rows with `size=0` (metadata-only, never downloaded) are removed (D56). Trackers, signatures and
1×1 pixels are not stored.

### `email_image.place_zone` — vertical position

| Value | Means | Example |
|---|---|---|
| `header` | `<header>` or top 12% of the body | a logo above the release |
| `top` | 12–40% | hero photo of the release |
| `middle` | 40–62% | a photo inside the article body |
| `bottom` | 62–88% | a closing photo |
| `footer` | `<footer>` or bottom 12% | signature logo |
| `attachment` | an attached file (no body position) | `image.png` |
| `document` | inside a PDF/DOCX | `word/media/image1.png` |
| `linked` | from a link (Drive/OneDrive/Box/web) | `Photo 1.jpg` |
| `gallery` | the local fallback | `xendit_….png` |
| `resolved` | only a resolved tracker URL (links) | decoded tracker |
| NULL | processed before `D54` | older rows |

### Other `email_image` value dictionaries

| Column | Values |
|---|---|
| `scope` | `all` (the stored set; media `picked` retired) |
| `kind` | `photo` · `logo` · `unknown` |
| `selection_role` | `candidate` · `logo` · `featured` (gallery) · `""` |
| `reason` | `""` (normal, all D56 rows) |
| `place_align` | `left` · `center` · `right` · `full` · `flow` (text links) · `""` |
| `place_container` | `body` · `header` · `footer` · `signature` · `table rXcY` · `list item` · `linked <source> <url>` · `attachment <file>` · `document <file>` |
| `place_confidence` | `high` (explicit align/table cell/header-footer) · `medium` (style or text offset) · `low` (default centre) · `""` |

### One annotated `email_image` row

```
name            bodyphoto-1.png
source          body
scope           all
kind            photo
path            /app/all_emails/Okinawa…/images/bodyphoto-1.jpg
width, height   1152 × 768
size            110336              ← bytes on disk (was `bytes`)
sha1            fddb7513a48ae0460084a66d5c9a2f3257987880
usable          1
created_at      2026-11-27T02:52:57Z
place_index     2  of place_total 4
place_ratio     0.2952              ← ~30% down the body
place_zone      top
place_align     left
place_container table r1c1
place_section   Dining options
place_near_text Teppanyaki IZUMIZAKI
place_confidence high
```

---

## 1b. `email_file` — one row per archived original (documents)

`D60`. Images stay in `email_image`; the article `.md` is `checklist.articleFile`.

| Column | Type | Meaning | Example |
|---|---|---|---|
| `id` | INTEGER PK | row id | `1` |
| `message_id` | TEXT | Gmail message id | `1a20b4ea78b65465` |
| `checklist_id` | INTEGER | `checklist.id` (filled later) | `445` |
| `name` | TEXT | archived file name | `NR_Q3 2026_Elridge_Final.pdf` |
| `mime` | TEXT | MIME type | `application/pdf` |
| `size` | INTEGER | size in bytes | `297565` |
| `sha1` | TEXT | hash of the bytes | `b3f1…` |
| `path` | TEXT | absolute path in `originals/` | `/app/all_emails/…/originals/<file>` |
| `kind` | TEXT | `pdf` / `docx` / `doc` / `txt` / `md` / `other` | `pdf` |
| `source` | TEXT | `attachment` / `drive` / `onedrive` / `box` / `google_doc` / `linked` | `attachment` |
| `created_at` | TEXT | written at (UTC) | `2026-11-28T08:00:00Z` |

New runs only (no backfill). Reader: `db.list_email_files(message_id)` (DB only).

---

## 2. `email_links` — one row per link occurrence

| Column | Type | Meaning | Example |
|---|---|---|---|
| `id` | INTEGER PK | row id | `351` |
| `message_id` | TEXT | Gmail message id | `1a21a626ed827dc9` |
| `checklist_id` | INTEGER | `checklist.id` | `440` |
| `link_type` | TEXT | kind of value | `http` |
| `source` | TEXT | how it was found | `html_href` |
| `confidence` | REAL | detector confidence | `0.95` |
| `candidates_json` | TEXT | other report URLs considered | `[]` |
| `created_at` | TEXT | written at (UTC) | `2026-11-27T05:53:20Z` |
| `scope` | TEXT | `all` (links) / `picked` (chosen report/speech) | `all` |
| `raw_url` | TEXT | exact URL as it appeared | `https://example.com/release?utm=…` |
| `final_url` | TEXT | resolved target (short/tracking links) | `https://example.com/release` |
| `scheme` | TEXT | `https` / `http` / `mailto` / `tel` / `""` | `https` |
| `host` | TEXT | host name | `example.com` |
| `url_path` | TEXT | URL path (not a file path) | `/release` |
| `anchor_text` | TEXT | anchor/visible text | `Read the report` |
| `link_role` | TEXT | what the link is for | `article` |
| `context` | TEXT | ~60 chars around the occurrence | `Read the report: https://…` |
| `is_tracker` | 0/1 | tracking/click wrapper | `0` |
| `is_social` | 0/1 | social network | `0` |
| `is_unsubscribe` | 0/1 | unsubscribe/preferences | `0` |
| `is_asset` | 0/1 | image/document asset link | `0` |
| `resolved` | 0/1 | `final_url` differs from `raw_url` | `1` |
| `place_index` | INTEGER | occurrence order in the body | `3` |
| `place_total` | INTEGER | total link occurrences | `7` |
| `place_ratio` | REAL | vertical position 0→1 | `0.4343` |
| `place_zone` | TEXT | same zones as media + `resolved` | `middle` |
| `place_align` | TEXT | `left`/`center`/`right`/`flow` | `center` |
| `place_container` | TEXT | `body`/`table rXcY`/`list item`/`header`/`footer`/`signature` | `table r2c1` |
| `place_section` | TEXT | nearest heading | `Stay plan with dinner` |
| `place_near_text` | TEXT | caption/surrounding text | `HERE` |
| `place_confidence` | TEXT | `high`/`medium`/`low`/`""` | `medium` |

### `email_links.link_type`

| Value | Means | Example |
|---|---|---|
| `http` | an http(s) URL | `https://example.com/release` |
| `mailto` | a `mailto:` link | `mailto:press@example.com` |
| `tel` | a `tel:` link | `tel:+60312345678` |
| `email` | a plain-text email address | `press@example.com` |
| `phone` | a plain-text phone number | `+60 3-1234 5678` |
| `anchor` | an in-page anchor (`#top`) | `#top` |
| `report` | the chosen report link (scope `picked`) | `https://example.com/report` |
| `speech` | the chosen speech link (scope `picked`) | `https://example.gov.my/ucapan` |

### `email_links.source`

| Value | Means | Example |
|---|---|---|
| `html_href` | an `<a href>` in the HTML | `Read the release` |
| `text` | a URL/email/phone visible in the text | `https://example.com/release` |
| `decoded` | resolved from `linksFound` (tracker target) | `https://example.com/article` |
| `docx_rels` / `pdf_uri` | a report link inside an attached DOCX/PDF | `https://example.com/report` |
| `email_body` | a report link found in the body text | `https://example.com/report` |

### `email_links.role`

| Value | Means |
|---|---|
| `article` | the linked article/release page |
| `web` | an ordinary website link |
| `internal` | the sender’s own site |
| `drive` | a Google Drive folder/file |
| `tracker` | a click-tracking wrapper |
| `social` | Facebook/X/Instagram/LinkedIn/YouTube… |
| `unsubscribe` | unsubscribe/preferences |
| `asset` | an image/document download |
| `report` / `speech` | the chosen report/speech |
| `other` | anything else (mailto/tel/plain contact) |

### One annotated `email_links` row

```
link_type       http
source          html_href
link_role       article
scope           all
raw_url         https://bit.ly/4k67EbF
final_url       https://reservations.example.com/booking?…
resolved        1
anchor_text     Read the full article
host            example.com
is_tracker      0
place_index     4  of place_total 7
place_ratio     0.72
place_zone      bottom
place_align     flow
place_container list item
place_section   Stay plan with dinner
place_near_text Stay plan with dinner: https://bit.ly/4k67EbF
place_confidence medium
```

---

## 3. `checklist` — the 14-column email contract (+ extras)

| Column | Meaning | Example |
|---|---|---|
| `id` | checklist row = **article id** | `440` |
| `subject` | email subject | `Fwd: [Press Release] …` |
| `threadId` | Gmail thread | `19a…` |
| `date` | email date (display form) | `Fri, 27 No` |
| `folderId` / `folderUrl` | Drive archive folder (when used) | `""` |
| `articleFile` | archived markdown file | `MSIG-….md` |
| `hasArticle` | an article was found | `true` |
| `hasPic` | a usable photo file exists | `true` |
| `hasLogo` | a standalone logo exists | `false` |
| `hasLogoInArticle` | a logo inside the article/DOCX | `true` |
| `hasImageInArticle` | a photo inside the article/DOCX | `true` |
| `subjectMatch` | subject matches the article | `true` |
| `subjectScore` | match score 0–100 | `90` |
| `readyToFilter` | passed the readiness check | `true` |
| `created_at` | row written (UTC) | `2026-11-27T05:53:20Z` |
| `replySent` / `replyTo` / `replyAt` | rejection reply state | `""` |
| `messageId` | Gmail message id | `1a21a626ed827dc9` |
| `rfc822MessageId` | RFC822 `Message-ID` | `<…@mail.gmail.com>` |
| `emailType` | `press_release` · `report` · `library_update` · (NULL old) | `press_release` |
| `article_hash` | short hash of the article text | `1e303398e203` |

Flags are stored as the strings `"true"`/`"false"` (not 0/1) because the row was designed for a sheet.

---

## 4. `emails` — the envelope only (no body)

| Column | Meaning | Example |
|---|---|---|
| `message_id` | Gmail message id (PK) | `1a21a626ed827dc9` |
| `from_name` | sender display name | `Editor MSME` |
| `from_email` | sender address | `editor@…` |
| `subject` | subject | `Fwd: …` |
| `received_at` | when saved | `2026-11-27T05:52:58Z` |
| `links_json` | all link URLs (JSON array) — duplicates `email_links` | `["https://…"]` |
| `attachment_count` | number of attachments | `4` |

## 5. `runs` — one receive attempt

| Column | Meaning | Example |
|---|---|---|
| `id` | run id (UUID) | `96bb2171-…` |
| `email_id` | Gmail message id | `1a21a626ed827dc9` |
| `subject` | subject at run time | `Fwd: …` |
| `status` | `running` · `success` · `needs_human` · `ai_error` · `error` | `success` |
| `created_at` | started at | `2026-11-27T05:53:13Z` |
| `error` | error text when not success | `""` |
| `model` | LLM model label | `deepseek/deepseek-flash` |

## 6. `pipeline_results` — the stage trace of one run

| Column | Meaning | Example |
|---|---|---|
| `run_id` | joins `runs.id` | `96bb2171-…` |
| `email_id` / `subject` | email identity | `1a21a626…` |
| `status` | run status | `success` |
| `stages` | JSON: `{stage: {status, detail}}` | `{"body_images": {"status":"done",…}}` |
| `row` | JSON: the checklist row as built | `{"hasPic":"true",…}` |
| `created_at` | written at | `2026-11-27T05:53:20Z` |

## 7. `filter_results` — one editorial verdict

| Column | Meaning | Example |
|---|---|---|
| `id` | row id | `45` |
| `checklist_id` | joins `checklist.id` | `440` |
| `run_id` / `threadId` | run/thread | `96bb2171-…` |
| `status` | `ok` / `error` | `ok` |
| `outcome` | `ACCEPT` · `EDITOR REVIEW` · `REJECT` · `ERROR` | `ACCEPT` |
| `weighted` | weighted score 0–100 | `70` |
| `gate` | `BORDERLINE` · `LOW_WEIGHTED_SCORE` · NULL | NULL |
| `confidence` | model confidence | `0.8` |
| `gates` / `scores` | JSON gate results / score breakdown | `{…}` |
| `verdict` | full verdict JSON | `{…}` |
| `model` | model used | `gemini-2.5-flash` |
| `article_hash` / `article_len` | text identity/length | `265ad16b9f5f` / `5917` |
| `battery` / `config_hash` | rubric snapshot | `{…}` |

## 8. Publish tables

| Table | One row is | Key columns |
|---|---|---|
| `repurpose_exports` | one ACCEPT article exported to the inbox | `checklist_id`, `folder`, `dest`, `status` (`exported`), `exported_at` |
| `repurpose_runs` | the latest engine run per folder | `folder`, `status`, `image_rung`, `run_json`-like fields |
| `repurpose_events` | an append-only engine event | `folder`, `event`, `detail`, `created_at` |

## 9. Partner timeline (`D46`)

| Table | One row is | Key columns |
|---|---|---|
| `images` | one image-selection decision per article | `article_id`, `path` (bare filename), `role`, `rung`, `selected`, `reason` |
| `stage_runs` | one stage execution | `run_id`, `article_id`, `stage`, `status` (currently empty) |
| `article_events` | a dashboard event | `article_id`, `stage`, `status`, `reason`, `created_at` |
| `validation_results` | one validator rule result | `article_id`, `run_id`, `rule_code`, `level`, `ok`, `detail` |

`images.path` is only a filename — it is **not** the email-media inventory; use `email_image` for
that.

## 10. Auth / ops tables (not about content)

`users`, `sessions`, `login_attempts`, `audit_log` (login/user/audit), `filter_config_versions`
(rubric snapshots), `gmail_watch`, `webhook_events`, `webhook_messages` (push cursor and queue).

---

## 11. Useful queries

```sql
-- every image in one email and where it sits
SELECT name, source, kind, width, height, size,
       place_zone, place_align, place_container, place_section,
       place_near_text, place_confidence
FROM email_image
WHERE message_id = '1a21a626ed827dc9' AND scope = 'all'
ORDER BY place_index;

-- only what the pipeline kept/archived
SELECT name, source, path, size
FROM email_image
WHERE message_id = '1a21a626ed827dc9'
  AND scope = 'all' AND size > 0;

-- every link and where it sits
SELECT link_type, role, raw_url, final_url,
       place_zone, place_align, place_container, place_near_text
FROM email_links
WHERE message_id = '1a21a626ed827dc9' AND scope = 'all'
ORDER BY place_index;

-- one email's result chain
SELECT c.id, c.subject, c.hasArticle, c.hasPic, c.readyToFilter, c.emailType,
       f.outcome, f.weighted, f.gate
FROM checklist c
LEFT JOIN filter_results f ON f.checklist_id = c.id
WHERE c.messageId = '1a21a626ed827dc9';
```

## 12. Gotchas

- `email_image.size` is **bytes**, not pixels; use `width`/`height` for pixels. `size=0` means the
  row is metadata-only. `D55` renamed `bytes` → `size`.
- `email_image` has one stored set (`scope='all'`, D56). The same bytes may be one file shared by
  several rows (one row per occurrence); the folder check compares **distinct paths**.
- `mediaCount` (editor) = distinct stored paths, not rows.
- Repurpose copies the archive `images/` folder, not a curated list.
- Source caps are configurable and one email is bounded by a 300 MB / 180 s budget (D56).
- Plain-text `email`/`phone` links currently have no `place_*` (P1, open); `http`/`mailto`/`tel`
  anchors do.
- NULL `place_*` = row written before `D54` or recovered by reconciliation (no HTML); re-running the
  email fills them.

# `email_links` — every column and every kind of link that can go in it

`email_links` is the index of the links in an email. It has **two shelves**:

- **`scope='all'`** — every occurrence parsed from the email (http, mailto, tel, plain email,
  plain phone, trackers, social, unsubscribe). Written early, before any AI.
- **`scope='picked'`** — **only the chosen report/speech link**, written after extract. A normal
  email has **0** picked links; that is not a bug.

Live: **345 rows — 344 `all`, 1 `picked`**.

## Final columns (after `D59`)

| Column | Type | Meaning | Example | Need / who uses |
|---|---|---|---|---|
| `id` | INTEGER PK | row id | `488` | internal |
| `message_id` | TEXT | Gmail message id | `1a20b4ea78b65465` | join to `checklist`/`emails`/`email_image` |
| `checklist_id` | INTEGER | `checklist.id` | `445` | ties the link to the result |
| `link_type` | TEXT | kind of value | `http` | filter/display |
| `source` | TEXT | how it was found | `text` | trace the parser path |
| `confidence` | REAL | detector confidence | `0.9` | audit |
| `candidates_json` | TEXT | other report URLs considered (picked only) | `["https://…/digital-2027", …]` | report evidence |
| `created_at` | TEXT | when written (UTC) | `2026-11-28T07:46:09Z` | audit |
| `scope` | TEXT | `all` / `picked` | `all` | which shelf |
| `raw_url` | TEXT | exact value as it appeared | `https://bit.ly/4k67EbF` | the truth |
| `final_url` | TEXT | resolved target (short/tracker links) | `https://reservations…` | the truth |
| `scheme` | TEXT | `https` / `http` / `mailto` / `tel` / `""` | `https` | analysis |
| `host` | TEXT | host name | `example.com` | analysis |
| `url_path` | TEXT | URL path | `/release` | analysis (**not** a file path) |
| `anchor_text` | TEXT | visible anchor/nearby text | `Read the report` | context |
| `link_role` | TEXT | what the link is for | `article` | filters (see §2) |
| `context` | TEXT | ~60 chars around the occurrence | `Read the report: https://…` | audit |
| `is_tracker` | 0/1 | tracking/click wrapper | `0` | filters |
| `is_social` | 0/1 | social network | `0` | filters |
| `is_unsubscribe` | 0/1 | unsubscribe/preferences | `0` | filters |
| `is_asset` | 0/1 | image/document asset link | `0` | filters |
| `resolved` | 0/1 | `final_url` differs from `raw_url` | `1` | filters |
| `place_index` | INTEGER | occurrence order in the body | `3` | “link 3 of 7” |
| `place_total` | INTEGER | total link occurrences | `7` | “link 3 of 7” |
| `place_ratio` | REAL | vertical position 0 top → 1 bottom | `0.4343` | exact spot |
| `place_zone` | TEXT | `header/top/middle/bottom/footer` + `resolved` | `middle` | where in the email |
| `place_align` | TEXT | `left/center/right/full/flow` | `center` | horizontal spot |
| `place_container` | TEXT | `body`, `table rXcY`, `list item`, `header`, `footer`, `signature` | `table r2c1` | structural spot |
| `place_section` | TEXT | nearest heading | `Stay plan with dinner` | section |
| `place_near_text` | TEXT | caption/nearby text | `HERE` | context |
| `place_confidence` | TEXT | `high/medium/low` | `medium` | how literal |

## 1. `link_type` — the value kind

| Value | Meaning | Example |
|---|---|---|
| `http` | an http(s) URL | `https://example.com/release` |
| `mailto` | a `mailto:` link | `mailto:press@example.com` |
| `tel` | a `tel:` link | `tel:+60312345678` |
| `email` | a plain-text email address | `press@example.com` |
| `phone` | a plain-text phone number | `+60 3-1234 5678` |
| `anchor` | an in-page anchor (`#top`) | `#top` |
| `report` | the chosen report link (picked) | `https://example.com/report` |
| `speech` | the chosen speech link (picked) | `https://example.gov.my/ucapan` |

## 2. `link_role` — what the link is for

| Value | Meaning |
|---|---|
| `article` | the linked article/release page |
| `web` | an ordinary website link |
| `internal` | the sender’s own site (`malaysiasme.com.my`) |
| `drive` / `onedrive` / `box` | a storage share |
| `tracker` | a click-tracking wrapper |
| `social` | Facebook/X/Instagram/LinkedIn/YouTube… |
| `unsubscribe` | unsubscribe/preferences |
| `asset` | an image/document download |
| `image` / `document` | a URL ending in an image/document extension |
| `report` / `speech` | the picked report/speech (link_role = link_type) |
| `other` | mailto/tel/plain email/phone, or anything else |

`link_role` is **not** a user role and not `email_image.selection_role`.

## 3. `source` — how the row was found

| Value | Meaning | Example |
|---|---|---|
| `html_href` | an `<a href>` in the HTML | `Read the release` |
| `text` | a URL/email/phone visible in the text | `https://example.com/release` |
| `decoded` | resolved from `linksFound` (tracker target) | `https://example.com/article` |
| `docx_rels` | a hyperlink inside an attached DOCX | `https://example.com/report` |
| `pdf_uri` | a `/URI` annotation in an attached PDF | `https://example.com/report` |
| `email_body` | a report link found in the body text | `https://example.com/report` |

## 4. `scope`

| Value | Meaning |
|---|---|
| `all` | every occurrence (inventory) |
| `picked` | the chosen report/speech only |

## 5. Placement (`D54`, P1 fixed in `D59`)

`place_zone`: `header` · `top` · `middle` · `bottom` · `footer` · `resolved` (tracker target with no
in-body copy) · `""` (old row). All cells in one table row share the row's zone.

`place_align`: `left` · `center` · `right` · `full` · `flow` (text link) · `""`.

`place_container`: `body` · `header` · `footer` · `signature` · `table rXcY` · `list item`.

`place_confidence`: `high` (explicit align/table cell/header-footer) · `medium` (text offset/style) ·
`low` (default centre) · `""`.

Plain-text `email` and `phone` rows now get `place_align='flow'`, a zone and `place_near_text`.

## 6. What data actually goes in — examples by situation

| Situation | Row data |
|---|---|
| Article page linked in the body | `link_type=http`, `link_role=article`, `raw_url=…`, `final_url=…`, `place_zone=middle`, `place_align=center` |
| Social footer link | `link_type=http`, `link_role=social`, `is_social=1`, `place_zone=footer` |
| Click tracker | `link_type=http`, `link_role=tracker`, `is_tracker=1`, `resolved=1`, `final_url=…` |
| Unsubscribe | `link_type=http`, `link_role=unsubscribe`, `is_unsubscribe=1`, `place_zone=footer` |
| Drive folder link | `link_type=http`, `link_role=drive`, `raw_url=drive.google.com/…` |
| “Download logo” link | `link_type=http`, `link_role=asset`, `is_asset=1` |
| `mailto:` anchor | `link_type=mailto`, `link_role=other`, `raw_url=mailto:…`, `place_align=flow` |
| Plain email address | `link_type=email`, `link_role=other`, `raw_url=press@example.com`, `place_align=flow` |
| Plain phone number | `link_type=phone`, `link_role=other`, `raw_url=+60…`, `place_align=flow` |
| Chosen report (picked) | `scope=picked`, `link_type=report`, `link_role=report`, `raw_url=final_url=…`, `candidates_json=[…]`, `place_zone=report` |
| Chosen speech (picked) | `scope=picked`, `link_type=speech`, `link_role=speech`, `place_zone=speech` |

The same URL can appear twice (an `<a href>` plus the visible text) with different `source`/anchor;
that is why `all` has more rows than distinct URLs.

## 7. Who writes and reads

| Writer | Scope | When |
|---|---|---|
| `db.save_email_link_index` ← `normalize.collect_links` | `all` | early, **before AI** |
| `db.save_email_link` ← `report_link.detect` / `gov_summary.capture` | `picked` | after extract; saved by `checklist.save_checklist` |

| Reader | Scope it gets | Use |
|---|---|---|
| `db.list_email_links(message_id)` | **default `picked`** | chosen report/speech |
| `db.primary_links(message_id)` | `picked` | feeds `meta.json` in `repurpose_export` |
| `db.list_checklist()` reportUrl/speechUrl subqueries | `picked` | editor/report link columns |
| `dashboard.api_editor_links(scope="all")` | `all` | `/api/editor/links` |
| tests | both | parser/storage regression |

## 8. Gotchas

- **Default scope is `picked`.** A caller that forgets `scope` sees only the chosen report/speech.
- **`picked` is 1 row in the whole DB.** A normal email has 0; not a bug.
- **Old rows are sparse:** pre-`D54` rows have NULL `place_*`; the old picked report row has NULL
  `raw_url/final_url/scheme/host/url_path`.
- **`D59` removed** `url` (derive `final_url or raw_url`), `anchor` (identical to `anchor_text`), and
  `is_primary` (only the picked row had 1; `scope='picked'` says it). `role` → `link_role`,
  `path` → `url_path`.
- `url_path` is the URL path, **not** a file path (`email_image.path` is the file).
- `confidence` is the detector confidence, not the placement confidence.

## 9. Queries

```sql
-- every link of one email, in body order
SELECT link_type, link_role, raw_url, final_url, place_zone, place_align,
       place_container, place_near_text, scope
FROM email_links
WHERE message_id = '1a20b4ea78b65465' AND scope = 'all'
ORDER BY place_index;

-- only real article/web links, no trackers/social/unsubscribe
SELECT raw_url, final_url, link_role
FROM email_links
WHERE message_id = '1a20b4ea78b65465' AND scope = 'all'
  AND is_tracker = 0 AND is_social = 0 AND is_unsubscribe = 0
  AND link_type = 'http';

-- the chosen report/speech link
SELECT link_type, coalesce(nullif(final_url,''), raw_url) AS url
FROM email_links
WHERE message_id = '1a162cc0b30af0e7' AND scope = 'picked';
```

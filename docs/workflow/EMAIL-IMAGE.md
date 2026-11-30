# `email_image` — every column and every kind of data that can go in it

`email_image` is the index of the images the receive step **stored**. The file lives in
`all_emails/<subject>/images/`; one row says what it is, where it came from, where it sat in the
email, and where the file is. The folder and this table must stay **1:1** (`D56`).

> The table was named `email_media` before `D58`; the name now matches the other image tables.
> Python helpers keep their old names (`db.list_email_media`, `db.save_email_media`) for back-compat.

```
all_emails/Listicle …/images/bodyphoto-1.png
    ↕   email_image row: name=bodyphoto-1.png, path=…/bodyphoto-1.png, size=854132
```

## The columns (final, after `D57`)

| Column | Type | Meaning | Example | Need / who uses |
|---|---|---|---|---|
| `id` | INTEGER PK | row id | `601` | internal reference |
| `message_id` | TEXT | Gmail message id | `1a21a626ed827dc9` | joins `checklist`/`emails`; every query |
| `checklist_id` | INTEGER | `checklist.id` | `440` | ties the image to the result |
| `name` | TEXT | file / occurrence name | `bodyphoto-1.png` | human label; file name in `images/` |
| `kind` | TEXT | `photo` / `logo` / `unknown` | `photo` | photos vs logos |
| `source` | TEXT | where it came from | `body` | origin (dictionary below) |
| `selection_role` | TEXT | what it is in the media set | `candidate` | `candidate` / `logo` / `featured` |
| `path` | TEXT | absolute path of the stored file | `/app/all_emails/…/images/bodyphoto-1.png` | open/copy; 1:1 check |
| `width` | INTEGER | pixel width | `900` | size rules |
| `height` | INTEGER | pixel height | `506` | size rules |
| `size` | INTEGER | file size in **bytes** | `854132` | real-file proof; budget/disk |
| `sha1` | TEXT | hash of the bytes | `55adff…70173` | dedupe: same bytes = one file |
| `usable` | 0/1 | vector or max side ≥ 200 px | `1` | publish floor |
| `chosen` | 0/1 | the gallery fallback picked it | `0` | only the N-1 gallery fallback |
| `created_at` | TEXT | when the row was written (UTC) | `2026-11-28T07:44:45Z` | audit |
| `scope` | TEXT | always `all` for images | `all` | compatibility; `picked` retired |
| `src` | TEXT | original URL when known | `https://i1.cmail20.com/…/Asset…png` | trace back to the email/source |
| `mime` | TEXT | MIME type | `image/png` | content type |
| `cid` | TEXT | Content-ID for inline images | `ii_1a21a63531fc…` | trace an inline image to its HTML part |
| `reason` | TEXT | legacy “why no file” note | `""` | audit; rows without files are removed |
| `alt` | TEXT | HTML `alt` text | `Kobe Beef image` | caption/alt |
| `title` | TEXT | HTML `title` | `""` | tooltip/alt |
| `place_index` | INTEGER | occurrence order in the body | `1` | “image 1 of 4” |
| `place_total` | INTEGER | total body images | `4` | “image 1 of 4” |
| `place_ratio` | REAL | vertical position 0 top → 1 bottom | `0.1116` | exact vertical spot |
| `place_zone` | TEXT | vertical zone | `header` | where in the email |
| `place_align` | TEXT | horizontal spot | `left` | left/center/right |
| `place_container` | TEXT | structural container | `table r1c1` | table/list/header/body |
| `place_section` | TEXT | nearest heading | `7. Double-Check the Paperwork…` | section |
| `place_near_text` | TEXT | caption / nearby text | `Teppanyaki IZUMIZAKI` | context |
| `place_confidence` | TEXT | `high/medium/low` | `high` | how literal |

---

## `source` — every kind of origin that can go in

| `source` | What it means | Example `name` | Example `src` | Example `place_container` |
|---|---|---|---|---|
| `body` | an HTML body image downloaded and stored | `bodyphoto-1.png` | `https://i1.cmail20.com/…/Asset…png` | `table r1c1` |
| `html_img` | an inline `cid:` image stored from the HTML part | `inline-ii_1a21….png` | `cid:ii_1a21…` | `body` |
| `attachment` | a file attached to the email | `image.png` | the Gmail attachment (no URL) | `attachment image.png` |
| `email_attachment` | legacy attachment-logo label (old runs) | `attachmentlogo-1.png` | — | `attachment …` |
| `doc_embed` | an image extracted from a PDF/DOCX (attached, Drive, OneDrive or Box) | `doc-NR_Q3_2026-docphoto-1.png` | `doc-NR_Q3_2026_…` | `document NR_Q3_2026.pdf` |
| `drive` | a linked Google Drive folder/file image | `Photo 1.jpg` | `drive:<file-id>` / `Photo 1.jpg` | `linked drive Photo 1.jpg` |
| `onedrive` | a linked OneDrive share image | `hero.jpg` | the share URL | `linked onedrive` |
| `box` | a linked Box press-kit image | `hero.jpg` | the Box URL | `linked box` |
| `web` | an image from a linked public article/page | `webphoto-9.jpg` | `https://oka-hvh.com/…/25_1212.jpg` | `linked web …` |
| `asset_link` | a direct “click to download” image | `assetlogo-1.png` | the download URL | `linked asset_link` |
| `gallery` | the local N-1 logo fallback (not in the email) | `xendit_….png` | — | `gallery fallback` |
| `archive` | an unknown source recovered by the reconciliation tool | a file with no name pattern | — | `linked archive` |

## `selection_role` — what the image is for

| Value | Meaning | Example |
|---|---|---|
| `candidate` | a normal usable image candidate | a body press photo |
| `logo` | classified as a logo | a 227×95 document logo |
| `featured` | the gallery fallback was chosen | `xendit_….png` |

## `kind` — how the image looks

| Value | Meaning | Example |
|---|---|---|
| `photo` | a real photo (dimensions say photo) | 900×506 body photo |
| `logo` | a logo/badge/wide banner | 227×95 document logo |
| `unknown` | could not classify | zero/odd dimensions |

## `scope`

| Value | Meaning |
|---|---|
| `all` | every stored image (the only value in `email_image`) |
| `picked` | retired for images (`D56`); `email_links` still uses `picked` for the chosen report/speech |

## `usable` / `chosen`

| Value | Meaning |
|---|---|
| `usable=1` | vector **or** max side ≥ 200 px → can be published |
| `usable=0` | below the floor (still stored if it is a real image) |
| `chosen=1` | the N-1 gallery fallback chose it |
| `chosen=0` | normal row |

## `mime` — common values

`image/png` · `image/jpeg` · `image/gif` · `image/webp` · `image/bmp` · `image/svg+xml` ·
`image/heic` · `image/tiff`

## `reason` (legacy)

`""` for every stored row after `D56`; older rows could say `not_downloaded`, `not_extracted`,
`no_dimensions`, `tracker`, `signature`. Rows with no real file are removed.

## `place_zone` — vertical zone

| Value | Meaning | Example |
|---|---|---|
| `header` | `<header>` or top 12% | logo above the release |
| `top` | 12–40% | hero photo |
| `middle` | 40–62% | body photo |
| `bottom` | 62–88% | closing photo |
| `footer` | `<footer>` or bottom 12% | signature logo |
| `document` | inside a PDF/DOCX | `doc-…-docphoto-1.png` |
| `linked` | from a link (Drive/OneDrive/Box/web/asset) | `Photo 1.jpg` |
| `attachment` | an attached file | `image.png` |
| `gallery` | the local fallback | `xendit_….png` |
| `""` | old row or no placement | — |

## `place_align` — horizontal spot

`left` · `center` · `right` · `full` · `flow` (text links) · `""` (attachments/docs/links, no box)

## `place_container` — structural container

`body` · `header` · `footer` · `signature` · `table rXcY` · `list item` ·
`document <file>` · `linked <source> <name>` · `attachment <file>` · `gallery fallback`

## `place_confidence`

`high` (explicit align / table cell / header-footer) · `medium` (style or text offset) ·
`low` (default centre, or no HTML) · `""`

---

## What data actually goes in — examples by source

| Situation | Row data |
|---|---|
| Body hero photo | `source=body`, `kind=photo`, `name=bodyphoto-1.png`, `place_zone=top`, `place_align=center`, `place_container=body` |
| Inline `cid:` logo | `source=html_img`, `kind=logo`, `name=inline-<cid>.png`, `cid=<cid>`, `place_zone=header` |
| Attached PNG | `source=attachment`, `kind=photo`, `name=image.png`, `place_zone=attachment`, `place_align=""` |
| Image inside an attached/Drive DOCX | `source=doc_embed`, `kind=logo`, `name=doc-<doc>-docphoto-1.png`, `place_zone=document`, `place_container=document <doc>` |
| Drive kit photo | `source=drive`, `kind=photo`, `name=Photo 1.jpg`, `place_zone=linked` |
| Web article photo | `source=web`, `kind=photo`, `name=webphoto-9.jpg`, `place_zone` from placement |
| “Download logo” link | `source=asset_link`, `kind=logo`, `name=assetlogo-1.png` |
| Gallery fallback | `source=gallery`, `chosen=1`, `selection_role=featured` |
| Reconciled unknown file | `source=archive`, placement empty |

## Same bytes → one file, several rows

If two pictures have identical bytes they have the same `sha1`; the archive writes **one file** and
both occurrences get a row pointing to that same `path`. Live example, checklist 445:
`doc-…-docphoto-1.png` and `doc-…-docphoto-2.png` share `sha1 5763a2…` and one file. Nothing is lost:
the second row keeps its own `name`, `place_*` and `source`.

## Who uses the table

| Consumer | How | What it shows |
|---|---|---|
| `/api/editor/images` (`dashboard.py`, `db.list_email_media`) | returns rows | images + placement for the editor/API |
| editor `mediaCount` / `galleryMedia` (`db.py`) | counts **distinct stored paths** | “N file(s)” per email |
| `tools/reconcile_email_media.py` | indexes existing folders, repairs paths, removes rows without files | folder ↔ table 1:1 |
| audits / analysis | SQL | image counts, which emails have a Drive photo, etc. |
| tests | `test_email_media`, `test_image_placement`, `test_media_store`, `test_placement_pipeline` | regression safety |

**Repurpose:** it copies the `images/` **folder**, not the table. The featured image the engine picks is
recorded in the separate `images` table (`images.selected=1`).

## Queries

```sql
-- every image of one email, in body order
SELECT name, source, selection_role, kind, width, height, size,
       place_zone, place_align, place_container, place_section, path
FROM email_image
WHERE message_id = '1a21a626ed827dc9' AND scope = 'all'
ORDER BY place_index;

-- folder vs table check
SELECT count(*) AS rows, count(DISTINCT path) AS files
FROM email_image
WHERE message_id = '1a21a626ed827dc9' AND scope = 'all' AND size > 0;

-- how many images by source
SELECT source, count(*) FROM email_image
WHERE message_id = '1a21a626ed827dc9' GROUP BY source;
```

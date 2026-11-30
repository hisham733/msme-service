# `email_file` — archived non-image originals

`email_file` is the index of the **documents** the receive step stored in
`all_emails/<subject>/originals/` (PDF, DOCX, DOC, TXT, MD). It is the document sibling of
`email_image`:

| Table | Holds |
|---|---|
| `email_image` | every stored **image** (body, attachment, doc-embed, Drive, web, …) |
| `email_file` | every stored **non-image original** (`originals/`) |
| `email_links` | every **link** occurrence |

> `email_file` is populated on **new runs only** (`D60`). Existing `originals/` files are not
> backfilled; the table starts sparse. The article `.md` is **not** a file row — it is
> `checklist.articleFile`.

## Columns

| Column | Type | Meaning | Example | Need / who uses |
|---|---|---|---|---|
| `id` | INTEGER PK | row id | `1` | internal |
| `message_id` | TEXT | Gmail message id | `1a20b4ea78b65465` | join to `checklist`/`emails` |
| `checklist_id` | INTEGER | `checklist.id` | `445` | attached later by `attach_assets_to_checklist` |
| `name` | TEXT | archived file name | `NR_Q3 2026_Elridge_Final.pdf` | human/file name |
| `mime` | TEXT | MIME type | `application/pdf` | consumers that need a type |
| `size` | INTEGER | file size in bytes | `297565` | real-file proof / disk |
| `sha1` | TEXT | hash of the bytes | `b3f1…` | identity/dedupe check |
| `path` | TEXT | absolute path in `originals/` | `/app/all_emails/…/originals/NR_Q3 2026_Elridge_Final.pdf` | open/copy |
| `kind` | TEXT | extension kind | `pdf` | filter kind (dictionary below) |
| `source` | TEXT | how the file arrived | `attachment` | origin (dictionary below) |
| `created_at` | TEXT | when written (UTC) | `2026-11-28T08:00:00Z` | audit |

## `kind` — the file type

| Value | Meaning |
|---|---|
| `pdf` | PDF document |
| `docx` | Word document |
| `doc` | legacy Word document |
| `txt` | plain text |
| `md` | markdown |
| `other` | any other archived extension |

## `source` — how the document arrived

| Value | Meaning | Example |
|---|---|---|
| `attachment` | a file attached to the email | `NR_Q3 2026_Elridge_Final.pdf` |
| `drive` | a document downloaded from a linked Google Drive kit | `Release.docx` |
| `google_doc` | a Google-native doc exported (Slides/Sheets/Docs → PDF) | `Deck.pdf` |
| `onedrive` | a document from a linked OneDrive share | `Release.docx` |
| `box` | a document from a linked Box press kit | `Release.docx` |
| `linked` | a fallback for a linked document when the exact source is unknown | — |

## What actually goes in

| Situation | Row data |
|---|---|
| PDF attached to the email | `source=attachment`, `kind=pdf`, `mime=application/pdf`, `path=…/originals/<file>` |
| DOCX in a Drive media kit | `source=drive`, `kind=docx` |
| Google Slides exported as PDF | `source=google_doc`, `kind=pdf` |
| Box/OneDrive press-kit doc | `source=box` / `onedrive` |
| Two originals with the same file name | **two rows**, two paths (the second has `_1`), never one overwriting the other |
| Article `.md` | **not** here; `checklist.articleFile` |

## Who writes and who reads

| Writer | When |
|---|---|
| `archive_email` returns `originals_saved` (one entry per file, with source/kind/mime) | during archive |
| `pipeline._save_file_inventory` → `db.save_email_file_index` | right after the image inventory |

| Reader | Use |
|---|---|
| `db.list_email_files(message_id)` | SQL/tools/audits (DB only, no API/UI by decision) |
| repurpose | copies the `originals/` folder; it does not read this table |
| `emails.attachment_count` | still the quick count |

## Gotchas

- **No backfill:** old emails' `originals/` files (350 live) have no rows until re-run.
- **No API/UI:** the table is DB-only; use SQL or `db.list_email_files`.
- **One row per file:** two identical documents with different names are two rows (and two files).
- `checklist_id` is empty until `attach_assets_to_checklist` runs (same as `email_image`).
- `path` always points at `originals/`; images are in `email_image` with `images/` paths.

## Queries

```sql
-- files of one email
SELECT name, kind, mime, size, source, path
FROM email_file
WHERE message_id = '1a20b4ea78b65465'
ORDER BY id;

-- documents by source
SELECT source, count(*), sum(size)
FROM email_file
GROUP BY source;

-- does the table cover the folder? (new runs)
SELECT count(*) AS rows, count(DISTINCT path) AS paths
FROM email_file
WHERE message_id = '1a20b4ea78b65465';
```

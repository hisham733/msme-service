# Five emails — the written record

*Reply 2026-11-26 (S20), message 2. One document created; no code changed.*

## 1. The document

**`docs/operations/RECEIVE-RUN-2026-11-26-five-emails.md`** — 220 lines, one flow diagram, listed under
`operations/` in `docs/INDEX.md`.

It records, for each of the five emails:

- **identity** — checklist row, run id, message id, sender, attachments;
- **shape** — what actually arrived (Drive kit, body text, attachments, photos-only folder, notice);
- **stage table** — decide → collect (candidates and scores) → extract (source, chars, confidence) →
  media scan → gallery → verify → archive → filter;
- **inventory** — links by role and type, media by source and kind, and what reached the `picked` shelf;
- **the saved row** and **why it ended the way it did**.

It also has a table of what each table received, the five things the batch proves, the side-effect
record, and the SQL to reproduce every figure.

⭐ Decision — §1: nothing to decide.

## 2. Findings worth knowing

- **Email 5 (MIYE) and email 1 share the same `image.png`** (identical sha1, 168,535 B) — the editor’s
  signature image. The MIYE email’s footer also points at `asiarecord.com`, so its `scope='all'`
  inventory holds those links too. That is correct: `all` records the email **as sent**, not a cleaned
  version.
- **MSIG (429)** is a complete release with a perfect subject match (100) and still not ready — no image,
  and the gallery has no MSIG alias.
- **OCBC (430)** is the full-media case: 374×98 logo and a 685×488 photo inside the DOCX were found by
  the deterministic scan, so `hasLogoInArticle` and `hasImageInArticle` are true.
- **MIYE (432)** proves `hasPic=true` alone is not readiness: the Drive folder held five photos and no
  document, so there was no article.
- **Google Workspace (431)** is a non-press email: no article, no links, no crash. Its `emailType` still
  reads `press_release` — that column is a type hint set at build time, not a content classifier.

⭐ Decision — §2: nothing to decide.

## 3. Verification

- Every figure in the document was read from `pipeline_results`, `checklist`, `email_links`,
  `email_media` and `filter_results` in this session: 21/11, 42/6, 9/8, 0/0 and 23/7 links/images for
  emails 428–432; ACCEPT 67 and 88; 48,513 tokens.
- The five traces all begin with `assets` and contain `collect` — the two stages the old image could not
  produce.
- `T-059` now links this record from its live-proof section.
- No code, test, page or prompt changed; the only register edit is that link inside the already-closed
  `T-059`.

⭐ Decision — §3: nothing to decide.

## 4. Still open from the previous reply

Two articles were accepted (rows 428, 430) but not exported; **6** accepted-not-exported articles exist
in total (three Meltwater duplicates). Options: leave them (recommended) or export the batch.

⭐ Decision — §4: export the accepted articles, or leave them? Not blocking.

## Recap

| Item | State |
|---|---|
| `docs/operations/RECEIVE-RUN-2026-11-26-five-emails.md` | created — 220 lines, per-email walkthrough |
| `docs/INDEX.md` | operations list updated |
| `todo/✅ T-059.md` | links the run record |
| Code / tests | untouched |

## What I recommend next

Read §2 of the record (MSIG) and §5 (MIYE) together — they are the two “not ready” shapes the team will
see most often, and they explain why media and article are separate flags. Then decide §4. Thinking
effort: none.

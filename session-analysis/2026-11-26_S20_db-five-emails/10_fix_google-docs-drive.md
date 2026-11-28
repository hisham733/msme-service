# 100 MIYE fixed — Google Docs inside a Drive folder are now read

*Reply 2026-11-26 (S20), message 10. Written after the fact; the build was done in the same session.*

## 1. Root cause

The Drive folder (`1b44PUJMYytcztcsCy8z_GckrLwJFPhU0`) holds **three Google Docs** —
`100 MIYE PRESS RELEASE_ENGLISH / MALAY / CHINESE` — plus five photos. `fetch_media_kit` only accepted
PDF, DOCX, DOC, TXT, MD and images, so every `application/vnd.google-apps.document` was **silently
skipped**: the run saw `docs: []`, `mediaKit: []`, only 5 images, and concluded “no article”.

A direct `docs.google.com/document/d/…` link already worked (`D23`); a Google Doc **inside a folder**
did not.

⭐ Decision — §1: nothing to decide.

## 2. Fix

- `msme/receive/drive_fetch.py`: while walking a kit, Google-native files are **exported** exactly like a
  direct link — Docs → text, Slides/Sheets → PDF (text + image scan), Drawings → PNG — recorded as
  originals with `googleNative: true`.
- `msme/receive/archive.py`: a Google-native original is saved through the **export** path, not a raw
  `files.get_media` download (which cannot return a Doc).
- Regression: `tests/test_drive_google_docs.py` (3 tests — text candidate + original, unsupported Google
  form skipped, archive exports instead of downloading).

⭐ Decision — §2: nothing to decide.

## 3. Live proof

`fetch_media_kit` now returns:

- docs: **EN 3,616 chars · BM 4,697 · ZH 1,879**; images: 5; originals: the three exported `.txt` files.
- Re-run of the email (`22aab9d9`, checklist row **434**): candidates 3, **C1 English** chosen,
  article 3,598 chars, **ready, score 95, ACCEPT 90**.
- Archived `all_emails/for 100 MIYE GALA DINNER 2026_2/` — article `.md`, 6 images, **3 originals**
  (the exported Docs).
- Row **433** (08:41) was a run before the rebuilt image; it still shows “no article” and is kept as
  history. The latest row (434) is the current result.

⭐ Decision — §3: nothing to decide.

## 4. Record and side effects

- `D23` extended with the “inside a folder” rule; `RECEIVE-STAGE.md` §4.3 and the 5-email run record
  updated; `NOW.md` notes the fix.
- Suite: **328 tests OK** at that point (now 331); `compileall` clean; image rebuilt and healthy.
- Replies and auto-repurpose were suppressed for the re-run, so the newly accepted article (434) is
  **not exported** — the accepted-unexported list is now 7.

⭐ Decision — §4: export the accepted articles, or leave them? Same open choice as before; not blocking.

## Recap

| Item | State |
|---|---|
| Google-native files in a Drive kit | exported (Docs text / Slides-Sheets PDF / Drawings PNG) |
| Archive originals | exported bytes, not a failed raw download |
| 100 MIYE | row **434**, ready 95, ACCEPT 90, 3 `.txt` originals |
| Tests | 3 new; suite green; `D23` extended |

## What I recommend next

Nothing on this bug. If you want the MIYE article published, decide §4 (export); otherwise it stays a
ready, accepted row waiting for an export.

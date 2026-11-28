# Receive docs — worked examples added

*Reply 2026-11-12 (S17), message 5.*

## 1. What changed

Added a `## Worked example` section to every receive file (12 files, 14 example sections).
Each one shows concrete input → code rule → output, so a reader can follow the mechanism
without reading the source.

| File | Example added |
|---|---|
| `README.md` | one Drive media-kit email end to end, plus 3 other real email shapes |
| `01-intake-and-queue.md` | a real Pub/Sub body → decoded history → queue rows → worker → duplicate replay |
| `02-normalize.md` | raw email → `cleanBody`; tracker/redirect link resolution; the model dict; a hallucinated link |
| `03-decide.md` | attachment+Drive email; press-kit-only email; hallucinated link cleared |
| `04-fetch-attachments-and-text.md` | 3 attachments → texts → candidates; 906-page PDF truncation; DOCX header vs body images; one failed attachment |
| `05-fetch-external-sources.md` | Drive kit with 2 speeches + report (scoring table); refused file; `/file/d/` that is a folder; web article signals; body logo vs photo; HTML asset link rejected |
| `06-collect-and-extract.md` | 7-candidate ranking table; AI output; both text fallbacks; `needs_human` cleared; fake `mediaKitLink` |
| `07-media-classification.md` | real dimension table (40×20, 250×87, 1033×275, 1414×2000, vector logo); DOCX location; usable-logo row |
| `08-library-update-and-gallery.md` | BPMB logo+HQ email → update store → promote/pending; gallery hit (tier 1 + tier 5) and ambiguity miss |
| `09-verify-and-readiness.md` | AI hallucination removed, then deterministic logo override; subject coverage arithmetic; readiness table; `ai_error` |
| `10-archive-media-and-checklist.md` | archive tree; `email_media` rows; report/speech links; checklist row JSON; reply reasons |
| `11-failures-statuses-and-limits.md` | five emails → five endings; step-by-step debugging for `needs_human`, `ai_error`, `library_update` |

The examples use the case shapes already in the project docs (MATRADE Drive kit, HARI EKSPORT
speeches, BPMB gallery, ACCA vector logo, Xendit) and are labelled illustrative where the exact
values are not structural.
⭐ Decision — §1: nothing to decide.

## 2. Verification

- Markdown only: no `.py`, test, register or config file changed.
- Relative-link check across the receive folder: **0 broken links**.
- 14 `## Worked example` sections confirmed by grep.
- No secret or live private value was copied into the docs.
⭐ Decision — §2: nothing to decide.

## Recap

| Item | State |
|---|---|
| Examples per receive file | 1+ each (14 sections) |
| Broken links | 0 |
| Code/tests touched | none |

## What I recommend next

Add one diagram per example-heavy file only if you want visual learners covered; otherwise the
next useful step is the same example treatment for **filter** (one real verdict walked through
the 3 gates + 11 weights). Small follow-up in this session; no compaction needed.

# Repurpose validation — explained with real articles

_How the vendored engine (`msme/repurpose/engine/`) checks a draft before it is published, with the
actual results of two live articles. Measured 2026-11-11 from `data/msme.sqlite3` (`validation_results`)
and each folder's `run.json`._

## 1. Where validation sits

```text
receive → filter (ACCEPT) → export to repurpose_inbox/<folder>/ → engine draft (LLM)
        → VALIDATION (mechanical, code) → pass: build the page · fail: re-draft up to retry_limit, then HOLD
```

- The **validator is code, not AI**: `msme/repurpose/engine/validate.py`. It reads three things:
  the folder's **`draft.md`** (the structured article), the **release text** (`*.md`), and the
  **images** (`images/`, `originals/`).
- It returns one row per rule: `{code, level, ok, detail}`.
  - **level** = the rule's severity: `fail` (blocks when `ok=0`) or `warn` (a note only).
  - **ok** = the result for this draft.
- Any `fail` rule with `ok=0` → the run is **HOLD** (not built). A `warn` never blocks.
- Results are stored in `validation_results` and mirrored in `run.json` (`validator.results`).
  The acceptance join is `db.article_timeline(article_id)`.

## 2. The rules

| Rule | What it checks | Level |
|---|---|---|
| `DRAFT_PARSE` | the draft has the contract sections (Branch/Title/Excerpt/Body/Categories/Images/Flags) | fail |
| `BRANCH_RECORDED` | branch is news / commentary / byline | fail |
| `TITLE_PRESENT` | a non-empty title | fail |
| `EXCERPT_WORDS` | news excerpt 25–42 words (commentary: no excerpt) | fail |
| `SUBHEADERS_3_8` | 3–8 H2 sections (news only) | fail |
| `QUOTES_SENTENCE_BOUNDARY` | every blockquote ends at `. ! ?` | fail |
| `DUPLICATE_SUBHEADER` | no repeated H2 | fail |
| `REPEATED_PARAGRAPH` | no identical paragraph (8+ words) twice | fail |
| `CATEGORIES_1_4` | 1–4 categories | fail |
| `CATEGORIES_BANNED` | never PILLARS / COLUMN | fail |
| `NO_CONTACTS_BOILERPLATE` | no URLs / emails / phones / "FOR IMMEDIATE RELEASE" / `###` in the body | fail |
| `NUMBERS_TRACE` | **every number in the draft must appear in the release** (no invented facts) | fail |
| `QUOTE_TRACE` | every quote segment appears **verbatim** in the release | fail |
| `ENTITY_TRACE` | dates must be in the release (**fail**); names/acronyms warn | fail/warn |
| `SENTENCE_SUPPORT` | each paragraph shares ≥20% of its content words with the release | warn |
| `FEATURED_EXISTS` | the featured image file is on disk (`images/`, `originals/`, folder, harvest) | fail |
| `FEATURED_NOT_A_CROP` | a header cropped out of a PDF is not published silently | fail |
| `FEATURED_DECLARED_ASSET` | a missing picture is a *named* asset, not a silent hold | fail |
| `FEATURED_RENAME_TOKEN` | the renamed file contains `_MALAYSIA-SME.` | fail |
| `FEATURED_CAPTION` | the featured image has a caption | fail |
| `CAPTION_CLEAN` | the caption has no editorial notes (`[FLAG]`, "confirm", …) | fail |
| `FEATURED_RUNG_D008` | rung ∈ people/logo/event key-visual/product; a GRAPH always fails | fail |
| `IN_BODY_COUNT` | ≤ 6 in-body images | fail |

## 3. Example A — a draft that PASSES (`Xendit`)

**Article:** “Xendit Report Finds Malaysia's E-Wallet Payments Up 286% as DuitNow QR Builds Regional
Links” · folder `31 of Malaysian cart abandonments…` · `checklist_id=423` · 23 rules, **all `ok`**.

The draft it validated:

- **Branch:** `**News**` (Xendit is the actor).
- **Title:** “Xendit Report Finds Malaysia's E-Wallet Payments Up 286% …”.
- **Excerpt (40 words):** “KUALA LUMPUR, 22 OCTOBER 2026 - E-wallet payment volume on Xendit's platform
  in Malaysia grew 286% between January 2025 and April 2026 …”.
- **Categories:** `business`, `technology` (2).
- **Headings (7):** DuitNow QR Passes 2.6 Million…, Regional Links…, Credit Card Volume…, A Missing
  Payment Option…, Cash-on-Delivery…, Payment Fraud…, About Xendit.
- **Featured image:** `xendit_07-November-2026_MALAYSIA-SME.png` (600×183, rung `logo`, renamed
  `Xendit_October_2026_MALAYSIA-SME.png`, caption “Xendit logo.”), 0 in-body images.

What each rule reported (actual `detail`):

| Rule | Result | Detail |
|---|---|---|
| DRAFT_PARSE | ok | 15 sections |
| BRANCH_RECORDED | ok | news |
| TITLE_PRESENT | ok | the title line |
| EXCERPT_WORDS | ok | **40 words** (25–42) — why it passed |
| SUBHEADERS_3_8 | ok | **7 H2** — inside 3–8 |
| QUOTES_SENTENCE_BOUNDARY | ok | 1 blockquote |
| DUPLICATE_SUBHEADER | ok | 7 unique |
| REPEATED_PARAGRAPH | ok | 17 distinct paragraphs |
| CATEGORIES_1_4 | ok | business, technology |
| CATEGORIES_BANNED | ok | none of PILLARS/COLUMN |
| NO_CONTACTS_BOILERPLATE | ok | clean |
| NUMBERS_TRACE | ok | **18 numbers traced** — all found in the release |
| QUOTE_TRACE | ok | 2 quote segment(s) traced |
| ENTITY_TRACE | ok (warn) | 3 dates, 11 names traced |
| SENTENCE_SUPPORT | ok (warn) | 17 paragraphs checked |
| FEATURED_EXISTS | ok | the PNG on disk |
| FEATURED_NOT_A_CROP | ok | supplied artwork |
| FEATURED_DECLARED_ASSET | ok | file on disk |
| FEATURED_RENAME_TOKEN | ok | `Xendit_October_2026_MALAYSIA-SME.png` |
| FEATURED_CAPTION | ok | “Xendit logo.” |
| CAPTION_CLEAN | ok | one factual sentence |
| FEATURED_RUNG_D008 | ok | logo |
| IN_BODY_COUNT | ok | 0 in-body |

**Reading it:** structure is fine (title, 40-word excerpt, 7 sections), the fact-trace rules found every
number and quote in the release (so nothing was invented), and the gallery logo is a real, renamed,
captioned featured image. → **build**.

> Note: before the gallery logo existed, this same article **HOLD**ed on `FEATURED_EXISTS` /
> `FEATURED_RENAME_TOKEN` / `FEATURED_CAPTION` — that is what a missing image looks like (see B).

## 4. Example B — a draft that FAILS (`Tourism`)

**Article:** “Tourism Malaysia Forges Strategic Collaboration With IOI Properties Group…” ·
folder `Tourism Malaysia Forges…` · `checklist_id=409` · status **HOLD**.

One rule failed:

| Rule | Result | Detail |
|---|---|---|
| NO_CONTACTS_BOILERPLATE | **fail** | `found: ['phone']` |

The offending paragraph:

> “SELANGOR, 28 OCTOBER 2026 - Tourism Malaysia and IOI Hospitality Sdn Bhd have exchanged Memorandum
> of Collaboration documents … under Visit Malaysia **2026-2027**.”

**The validator’s phone regex matched the date range `2026-2027`.** That is a **false positive** — a
real bug in `NO_CONTACTS_BOILERPLATE` (`validate.py`), not a real phone number:

```text
regex:  \+?\d[\d\s()-]{7,}\d
input:  "Visit Malaysia 2026-2027."
match:  "2026-2027"     <-- a year range, not a phone
```

So the article was held for a date range. **Fix (recommended):** count digits, not characters — require
**≥9 digits** for a phone, so `2026-2027` (8 digits) is not flagged, while `03-1234 5678` (10) is.
We should fix this before it holds more articles.

## 5. Where to see the results

- **DB:** `validation_results` (`article_id`, `run_id`, `rule_code`, `level`, `ok`, `detail`).
- **One call:** `db.article_timeline(article_id)` → the receive/filter/repurpose rows + every validation
  row + events.
- **Folder contract:** `repurpose_inbox/<folder>/run.json` → `validator: {ok, results: [...]}`.
- **UI:** `/repurpose.html` and `/editor.html` show the status and the failing rules.

## 6. How to run it

- Engine: `python3 -m msme.repurpose.engine.run validate --folder "<folder>"` (or the in-process runner).
- Tests: `python3 -m unittest tests.repurpose.test_pipeline -q` (the fact-trace group) and the full suite.
- Nothing is published unless `validator.ok` is true; on failure the runner re-drafts up to the retry
  limit, then HOLDs.

## 7. Known issue to fix

`NO_CONTACTS_BOILERPLATE` treats any `dddd-dddd` as a phone (e.g. `2026-2027`). Recommendation: require
**≥9 digits** (and ignore a pure year range). This turned a valid Tourism article into a HOLD.

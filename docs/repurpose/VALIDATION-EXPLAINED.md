# Repurpose validation — one article, every check

_How the vendored engine (`msme/repurpose/engine/validate.py`) checks a draft, shown on **one real
article** with its actual content. Measured 2026-11-11 from `validation_results`, the draft, and the
release text._

**The article:** “**Xendit Report Finds Malaysia's E-Wallet Payments Up 286% as DuitNow QR Builds
Regional Links**” · `checklist_id=423` · folder `31 of Malaysian cart abandonments…` · model
`deepseek-flash` · **all 23 rules pass** (status `validated`, published).

```text
receive → filter ACCEPT → export to repurpose_inbox/<folder>/ → LLM draft
        → VALIDATION (code) → pass: build · fail: re-draft (retry limit), then HOLD
```

The validator reads **three things**: the folder's `draft.md`, the **release text**
(`Malaysias-real-time-payment-network-strengthens-regional-connections-as-e-wallet.md`), and the
**images** (`images/`). Each rule returns `{code, level, ok, detail}` — `level` is the rule's severity
(`fail` blocks, `warn` notes), `ok` is the result.

## Rule definitions (all 23)

`level` = the rule's severity: **fail** blocks (HOLD) when `ok=0`; **warn** is a note only.

| Rule | Definition | Level |
|---|---|---|
| `DRAFT_PARSE` | The draft parses into the contract sections: Branch, Title, Excerpt, Body, Categories, Images, Flags. | fail |
| `BRANCH_RECORDED` | The article type is explicitly recorded — `news`, `commentary`, or `byline`. | fail |
| `TITLE_PRESENT` | The article has a non-empty title line. | fail |
| `EXCERPT_WORDS` | A news excerpt is **25–42 words** (commentary: no excerpt). | fail |
| `SUBHEADERS_3_8` | A news article has **3–8 H2** sections (commentary: none). | fail |
| `QUOTES_SENTENCE_BOUNDARY` | Every blockquote ends at a sentence boundary (`.` `!` `?`). | fail |
| `DUPLICATE_SUBHEADER` | Each heading appears once (no repeated H2). | fail |
| `REPEATED_PARAGRAPH` | No identical paragraph (8+ words) appears twice. | fail |
| `CATEGORIES_1_4` | The article has **1–4** categories. | fail |
| `CATEGORIES_BANNED` | The reserved categories **PILLARS** and **COLUMN** are never used. | fail |
| `NO_CONTACTS_BOILERPLATE` | The body has no URLs, emails, phones, “FOR IMMEDIATE RELEASE”, or `###`. | fail |
| `NUMBERS_TRACE` | **Every number in the draft must appear in the release** (no invented facts). | fail |
| `QUOTE_TRACE` | **Every quote segment must appear verbatim in the release.** | fail |
| `ENTITY_TRACE` | Dates must be in the release (**fail**); names/acronyms only **warn**. | fail/warn |
| `SENTENCE_SUPPORT` | Each paragraph shares **≥20%** of its content words with the release. | warn |
| `FEATURED_EXISTS` | The featured image file exists on disk (`images/`, `originals/`, folder, harvest). | fail |
| `FEATURED_NOT_A_CROP` | The featured file is supplied artwork or a real embedded image — not a page-header render. | fail |
| `FEATURED_DECLARED_ASSET` | If no usable file exists, the Images block must **declare** the kind + subject (a named asset, not a silent hold). | fail |
| `FEATURED_RENAME_TOKEN` | The renamed file contains **`_MALAYSIA-SME.`**. | fail |
| `FEATURED_CAPTION` | The featured image has a non-empty caption. | fail |
| `CAPTION_CLEAN` | The caption has no editorial notes (`*(`, `[FLAG]`, “confirm”, “unverified”). | fail |
| `FEATURED_RUNG_D008` | The rung is one of people / portrait / logo / event key-visual / event visual / product; a **GRAPH always fails**. | fail |
| `IN_BODY_COUNT` | At most **6** in-body images. | fail |

## The article at a glance (what the checks look at)

- **Branch:** `news`
- **Title:** “Xendit Report Finds Malaysia's E-Wallet Payments Up 286% as DuitNow QR Builds Regional Links”
- **Excerpt (40 words):** “KUALA LUMPUR, 22 OCTOBER 2026 - E-wallet payment volume on Xendit's platform
  in Malaysia grew 286% between January 2025 and April 2026, the fastest of six Southeast Asian markets
  studied…”
- **Categories:** business, technology
- **Headings (7):** DuitNow QR Passes 2.6 Million Acceptance Points · Regional Links Extend Malaysia's
  Real-Time Rails · Credit Card Volume Rises 152% Alongside E-Wallets · A Missing Payment Option Drives
  Abandoned Carts · Cash-on-Delivery Slips to a Marginal Share · Payment Fraud Expected to Grow as a
  Concern · About Xendit
- **Paragraphs:** 17 · **Blockquote:** 1 (2 segments)
- **Featured image:** `xendit_07-November-2026_MALAYSIA-SME.png` (rung `logo`, renamed
  `Xendit_October_2026_MALAYSIA-SME.png`, caption “Xendit logo.”) · **in-body:** 0

## The 23 checks on this article

### Structure and form

| Rule | What it examined in *this* article | Result |
|---|---|---|
| `DRAFT_PARSE` | the 15 sections (Branch, Title, Excerpt, Body, 7 heading sections, Categories, Images, Flags, Final check) | ✅ 15 sections |
| `BRANCH_RECORDED` | `## Branch` = `**News**` (Xendit is the actor) | ✅ news |
| `TITLE_PRESENT` | the title line above | ✅ |
| `EXCERPT_WORDS` | the 40-word excerpt (counted without the `-` dateline dash) | ✅ 40 (25–42) |
| `SUBHEADERS_3_8` | the **7** H2 headings listed above | ✅ 7 (inside 3–8) |
| `CATEGORIES_1_4` | `business`, `technology` | ✅ 2 |
| `CATEGORIES_BANNED` | neither is PILLARS or COLUMN | ✅ none |
| `IN_BODY_COUNT` | `## Images` → `**in_body[]** (none)` | ✅ 0 (≤6) |

### Clean body

| Rule | What it examined in *this* article | Result |
|---|---|---|
| `NO_CONTACTS_BOILERPLATE` | the 17 body paragraphs: **no URL, no email, no phone, no “FOR IMMEDIATE RELEASE”, no `###`** | ✅ clean |
| `QUOTES_SENTENCE_BOUNDARY` | the one blockquote, which ends `… businesses risk losing the sale."` | ✅ 1 blockquote |
| `DUPLICATE_SUBHEADER` | the 7 headings are all different | ✅ 7 unique |
| `REPEATED_PARAGRAPH` | 17 paragraphs, none identical (8+ words) | ✅ 17 distinct |

### No invented facts (the release is the source of truth)

| Rule | What it examined in *this* article | Result |
|---|---|---|
| `NUMBERS_TRACE` | **all 18 numbers** in the draft/excerpt found in the release | ✅ 18 traced |
| `QUOTE_TRACE` | **both quote segments** appear verbatim in the release | ✅ 2 traced |
| `ENTITY_TRACE` | 3 dates + 11 names, all present in the release | ✅ (warn) 3 dates, 11 names |
| `SENTENCE_SUPPORT` | all 17 paragraphs share ≥20% of their content words with the release | ✅ (warn) 17 checked |

The 18 numbers the draft used, each confirmed in the release:
`8 · 10 · 12 · 22 · 25 · 28 · 31 · 48 · 80 · 152 · 2.6 · 286 · 1000 · 2024 · 2025 · 2026 · 2027 · 6000`
(0 missing). The quote: *“Malaysia shows why businesses need to give shoppers a choice of ways to pay,”
said Nazim Ali, President of Xendit…* — both segments found verbatim.

### The image

| Rule | What it examined in *this* article | Result |
|---|---|---|
| `FEATURED_EXISTS` | `images/xendit_07-November-2026_MALAYSIA-SME.png` on disk (600×183) | ✅ |
| `FEATURED_NOT_A_CROP` | it is the supplied logo, not a PDF header crop | ✅ |
| `FEATURED_DECLARED_ASSET` | a real file (not a declared-only asset) | ✅ file on disk |
| `FEATURED_RENAME_TOKEN` | renamed `Xendit_October_2026_MALAYSIA-SME.png` contains `_MALAYSIA-SME.` | ✅ |
| `FEATURED_CAPTION` | `caption: "Xendit logo."` | ✅ |
| `CAPTION_CLEAN` | no `[FLAG]`, “confirm”, “unverified” in the caption | ✅ |
| `FEATURED_RUNG_D008` | `rung: logo` (allowed; a GRAPH would fail) | ✅ |

## What a fail looked like — on the same article

Before the gallery logo existed, this **same** Xendit draft **HOLD**ed with three failing image rules:

```text
fail FEATURED_EXISTS         (none supplied)
fail FEATURED_RENAME_TOKEN   (blocked)
fail FEATURED_CAPTION        missing
```

That is the validator doing its job: the article structure and facts were fine, but there was **no
featured image on disk**, so it could not be published. Once the table-driven export copied the Xendit
logo into `images/` and the `## Images` block named it, the three rules passed and the page built.

## Where to see this

- **DB:** `validation_results` (`article_id`, `run_id`, `rule_code`, `level`, `ok`, `detail`).
- **One call:** `db.article_timeline(423)` → checklist + filter + repurpose + every validation row.
- **Folder:** `repurpose_inbox/<folder>/run.json` → `validator: {ok, results}`.
- **UI:** `/repurpose.html`, `/editor.html`.

## Run it

- `python3 -m msme.repurpose.engine.run validate --folder "<folder>"` (or the in-process runner).
- Tests: `python3 -m unittest tests.repurpose.test_pipeline -q` (fact-trace group) + the full suite.
- A `fail` with `ok=0` → re-draft up to the retry limit, then **HOLD**; nothing is published unless
  `validator.ok` is true.

## One known issue (seen on another article)

`NO_CONTACTS_BOILERPLATE` uses `\+?\d[\d\s()-]{7,}\d`, which also matches a year range like
**`2026-2027`** — it held a valid Tourism article as a “phone”. Fix: require **≥9 digits**, so a real
`03-1234 5678` still fails but a date range does not.

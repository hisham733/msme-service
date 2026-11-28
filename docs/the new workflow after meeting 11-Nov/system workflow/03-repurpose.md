# Stage 3 — Repurpose

*An ACCEPT article becomes a validated, locally published page.*
Main code: `msme/repurpose/` (export → runner → vendored engine).

## The shape

One folder = one article. The exporter copies the accepted article and its media into
`repurpose_inbox/<subject>/`; the runner feeds one folder at a time to the engine.

```mermaid
flowchart LR
  DB[(filter_results<br/>latest ACCEPT only)] --> EX[repurpose_export.py]
  AR[(all_emails/<subject>/)] --> EX
  EM[(email_media / email_links)] --> EX
  EX --> IN[repurpose_inbox/<subject>/<br/>article.md · images/ · originals/ · meta.json]
  IN --> SC[scan: pending queue]
  SC --> DR[draft.md via DeepSeek]
  DR --> IMG[imgselect replaces the Images section]
  IMG --> VA{validate.py<br/>23 checks}
  VA -- fail --> FB[re-prompt with the failure list]
  FB --> DR
  VA -- pass --> BS[build_site]
  VA -- retries exhausted --> HOLD[HOLD]
  BS --> SITE[repurpose_site/articles/<slug>.html]
  BS --> IDX[repurpose_site/index.html + data/articles.js]
```

## 1. Export — `msme/repurpose/repurpose_export.py`

`_accepted_latest()` (`:43`) reads `filter_results` joined to `checklist`, keeps the **latest
version per article key**, and retains only `outcome == ACCEPT`. For each accepted article:

- find the archive folder by `articleFile`, preferring `received-*` buckets and newest mtime
  (`_source_folder:63`);
- copy the article, then media from the **table-driven** `email_media` rows (the receive stage's
  chosen image, including the N-1 gallery fallback) into `images/` (`_copy_media:132`);
- copy `originals/` and `link.md` when present;
- write `meta.json` with the report/speech link (`_write_meta:99`) — the link the validator
  forbids inside `draft.md`;
- record `repurpose_exports` (`checklist_id`, `filter_result_id`, folder, article/config hash,
  weighted, status).

If a folder already has `run.json`/`draft.md`, the exporter **keeps the engine work** and only
adds missing media and the link — it never destroys an in-progress draft.

Dry-run is the default; `--apply` writes. The app can also call this automatically when
`ENABLE_AUTO_REPURPOSE` is on.

## 2. Runner — `msme/repurpose/runner.py`

- `start()` (`:121`) starts **one daemon thread** when `REPURPOSE_INPROCESS=true`
  (called from `msme/__main__.py:13`).
- `_loop` (`:95`) polls for `pending` folders; `run_folder` (`:51`) processes exactly one.
- A `threading.Lock` guarantees the engine is never called twice at once.
- `trigger(folder)` (`:136`) runs a short-lived thread for a manual click; returns false when busy.
- `run_folder` mirrors the engine's `run.json` into `repurpose_runs` and writes
  `repurpose_events`; the folder contract stays `run.json`, the DB is the mirror.

CLI equivalents: `python3 -m msme.repurpose.repurpose_worker --once`,
`python3 -m msme.repurpose.repurpose_export --apply`.

## 3. Engine — `msme/repurpose/engine/`

| File | Role |
|---|---|
| `config.py` | config built from `msme.paths` + settings; **no engine config files**; DeepSeek model/retry from settings |
| `scan.py` | folder contract and queue (`select_queue` = one at a time by default) |
| `llm_step.py` | `draft_release`: system prompt = the two `SKILL.md` files; writes `draft.md` |
| `imgselect.py` | reads pixels with a vision model and **replaces** the model's `## Images` section |
| `validate.py` | 23 mechanical checks |
| `run.py` | `run_one` = draft → validate loop → build |
| `build_site.py` | renders validated folders into `repurpose_site/` |
| `manifest.py` | `run.json` read/write (status, usage, validator results) |
| `usage.py`, `preflight.py`, `harvest.py`, `assets.py`, `parser.py`, `vision.py` | supporting stages |

`llm_step.draft_release` (`:90`) sends the release text, the supplied image filenames, and a
strict `DRAFT_CONTRACT`; on retry it appends the exact failed checks (`feedback`). The model's
image choice is **discarded** and replaced by `imgselect` (`:119-133`) — the prose model must
not invent a filename or guess who is in a photo.

## 4. The 23 validation checks — `validate.py` `RULEBOOK:19`

A draft passes only when **no `fail`-level** check remains; `warn` does not block.

| Group | Checks |
|---|---|
| Contract | `DRAFT_PARSE` (sections parse) · `BRANCH_RECORDED` (news/commentary/byline) · `TITLE_PRESENT` |
| News shape | `EXCERPT_WORDS` 25–42 · `SUBHEADERS_3_8` (3–8 H2, commentary none) |
| Copy integrity | `QUOTES_SENTENCE_BOUNDARY` · `DUPLICATE_SUBHEADER` · `REPEATED_PARAGRAPH` |
| Taxonomy | `CATEGORIES_1_4` · `CATEGORIES_BANNED` (never PILLARS/COLUMN) |
| Clean body | `NO_CONTACTS_BOILERPLATE` (no URL/email/phone/`FOR IMMEDIATE RELEASE`/`###`) |
| Fact trace | `NUMBERS_TRACE` (fail) · `QUOTE_TRACE` (fail) · `ENTITY_TRACE` (dates fail, names/acronyms warn) · `SENTENCE_SUPPORT` (warn, <20 % overlap with release) |
| Featured image | `FEATURED_EXISTS` · `FEATURED_RENAME_TOKEN` (`_MALAYSIA-SME.`) · `FEATURED_CAPTION` · `CAPTION_CLEAN` · `FEATURED_RUNG_D008` (never a graph) · `FEATURED_DECLARED_ASSET` · `FEATURED_NOT_A_CROP` (document header render) |
| In-body | `IN_BODY_COUNT` (0–6) |

The fact-trace checks are the core guarantee: the release text is the **only** fact source, so
every number in body+excerpt must appear in the release, every blockquote must appear verbatim,
and new dates are a failure (new names are a warning). See `docs/repurpose/VALIDATION-EXPLAINED.md`
for a single-article walkthrough.

## 5. Retry, HOLD, statuses

`run.validate_with_loop` (`engine/run.py:22`): validate → if fail, re-prompt with the failure
list, up to `retry_limit` (default 2) → if still failing, `HOLD`. A human must then decide; a HOLD
is never silently published.

| Status | Meaning | On the site? |
|---|---|---|
| `queued` | exported, worker not started | no |
| `pending` | folder exists, no draft | no |
| `drafting` | model writing | no |
| `drafted` | draft exists, not validated | no |
| `validated` | all fail-level checks passed | yes, after build |
| `validate-failed` | failed, retries remain | no |
| `HOLD` | retries exhausted; human decision | no |
| `rendered` | page exists in `repurpose_site/articles/` | yes |
| `error` | engine/export failure | no |

The `/repurpose.html` badge maps green (`validated`/`rendered`), amber
(`queued`/`drafted`/`validate-failed`), red (`HOLD`/error).

## 6. Build and publish

`build_site.build_all` regenerates the site from every validated folder: article pages under
`repurpose_site/articles/`, plus `index.html` and `data/articles.js`. "Publish" today means
**local publish only** — no WordPress post, and the uploader is an interface stub.

> `repurpose_site/` must stay **writable**. A read-only `:ro` mount caused a real publish
> failure; the fix was to make it writable again.

## 7. The boundary with receive

- Receive guarantees the material: one article `.md`, its media in `email_media`, the
  report/speech link in `email_links`.
- Repurpose never edits `all_emails/` or the engine inputs in place — it copies.
- If the image stage finds no usable picture, the engine records an `image-error` (a
  receive-stage error surfaced here), not a silent editorial HOLD.

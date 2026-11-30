# docs/ — INDEX

_Docs are grouped by topic. Files the **code reads or writes by name stay flat at `docs/` root** —
moving them would break the Report Manager, the Lab or verdict logging (`D4`, `D39`)._

## Folders

| Folder | What it holds |
|---|---|
| `workflow/` | how the service works: architecture, the receive and database references, code map |
| `filter/` | Jev rules, gate definitions and comparisons; `filter/experiments/` keeps the superseded variant runs |
| `meetings/` | `2026-09-21/`, `2026-10-29/`, `2026-10-30/` (call + sources), `2026-11-09/` (next-call brief and decision list) |
| `operations/` | runbooks and reports: production email setup, token cost, not-ready list, sender asks, weekly reports, repurpose integration |
| `new-rules/` | specs for the N-rules from the 30-Oct call (N-1 gallery, N-2 library update, N-3 report link, N-4 government summary, N-5 contribute, N-6 email link, N-7 chunk rules, N-8 agent name, N-10 fact trace) |
| `repurpose/` | vendored upstream engine docs (`GUIDE`, `IMAGE_GUIDE`, `VISION_MODEL`, `INTEGRATION_CONTRACT`, `KNOWN_ISSUES`, `FILTER_KIT`), the referenced decisions and `UPSTREAM.md`; the engine runs in-process (`D40`, `T-050`) |
| `reference/` | client source material (guideline, deck, `FILTER-RULES.pdf`, email issues) + `future-mysql/` |
| `the new workflow after meeting 11-Nov/` | post-11-Nov orientation set: filter and repurpose stages, the agent/AI rules, and the status/limits notes in `system workflow/` |


> **Archived receive docs (2026-11-22, `D49`).** The older receive references
> (`RECEIVE-STAGES-EXPLAINED.md`, `RECEIVE-WORKFLOW-7-EMAIL-EXAMPLES.md`, `WORKFLOW.md`,
> `WORKFLOW-RECEIVE-TO-PUBLISH.md`, `MEDIA-SOURCE-DECISION.md`, `receive_feedback.md`, `01-receive.md`
> and the 11-part receive set) were moved unchanged to `delet/old-docs/receive/`. Use
> `workflow/RECEIVE-STAGE.md` for how receive works today.
>
> **Archived database docs (2026-11-22, `D50`).** `DATABASE-FLOW.md`, `05-database.md` and the
> 2026-11-11 `database-schema.*` graph were moved unchanged to `delet/old-docs/database/`. Use
> `workflow/DATABASE.md`.

### `workflow/`

| File | What it is |
|---|---|
| `ARCHITECTURE.md` | historical whole-system architecture — keep as written (`D5`) |
| `RECEIVE-STAGE.md` | **the single receive reference**: every stage with diagrams, caps, failure rules, five worked examples, and the stage trace (T-059/D48, 2026-11-21; `D49`) |
| `DATABASE.md` | **the single database reference**: write path, 22-table catalogue with live counts, joins, full column map (`database-schema.svg/.png/.dot`), checklist contract, scopes, statuses, queries, gotchas, migrations and the full schema (`D50`, 2026-11-22) |
| `DATABASE-COLUMNS.md` | **plain-language column/value dictionary**: every column of the core tables (esp. `email_image` / `email_links`) with meaning and an example, plus what each enum value means (`source`, `place_zone`, `link_type`, `selection_role`, …); `size` replaces `bytes` (`D55`); columns trimmed (`D57`) |
| `EMAIL-IMAGE.md` | **`email_image` in one page**: every final column with its need and who uses it, exhaustive value options for `source`/`selection_role`/`kind`/`place_*`, the data that goes in each source, what `D57` removed, same-bytes/sha1, and the 1:1 folder rule (`D56`); table renamed (`D58`) |
| `EMAIL-LINKS.md` | **`email_links` in one page**: every column, `link_type`/`link_role`/`source`/`scope`/`place_*` dictionaries, examples by situation, who writes/reads (all vs picked), gotchas, and what `D59` cleaned |
| `EMAIL-FILES.md` | **`email_file` in one page**: archived non-image originals (PDF/DOCX/TXT/MD), columns, `kind`/`source` dictionaries, examples, who writes/reads, and the new-runs-only rule (`D60`) |
| `CODE-MAP.md` | the `msme/` package layout and import rules (`D38`) |

### `filter/`

| File | What it is |
|---|---|
| `FILTER-LOGIC.md` · `FILTER-REVIEW.md` | historical rule descriptions kept as **test variants** — do not reconcile (`D5`) |
| `FILTER-WORKFLOW.md` | the filter pipeline and battery reference |
| `GATE-DEF-COMPARISON.md` · `GUIDELINE-MAPPING.md` | gate-definition comparisons and the guideline mapping |
| `JEV.md` · `JEV-WEAKNESSES.md` · `1_JEV_*` · `2_JEV_*` | Jev input/output reference and weakness notes |
| `QUESTION-SPLIT.md` · `LEARNING-RUN.md` · `SYSTEM-UPDATE-POSITIVE.md` · `best-*` · `jev-way-*` | wording experiments and learnings |
| `COMPARE-*.md` · `filter-test-report-20.md` · `test-filter-report.md` · `GATE-TEST-RESULTS.xlsx` | comparison/test evidence |
| `original-gates.xlsx` | original gate variant — keep (`D5`) |
| `experiments/` | superseded JSON/MD variant runs (datasets, matrices, verdicts) |

### `meetings/`

| Folder | What it holds |
|---|---|
| `2026-09-21/` | kickoff transcript |
| `2026-10-29/` | the MSME meeting runbook |
| `2026-10-30/` | the guideline-review transcript, `NEXT_MEETING.md`, and the source zip |
| `2026-11-09/` | `MEETING-BRIEF-2026-11.md` (30-Oct outcomes + next call) and `MEETING-DECISIONS-2026-11.md` (open decisions) |

### `operations/`

`PRODUCTION-EMAIL-SETUP.md` · `PROCESS-TOKEN-COST.md` · `NOT-READY-TO-FILTER-2026-10-22.md` ·
`SENDER-ASKS-2026-10-22.md` · `WEEKLY-REPORT-2026-10-24.md` · `AI-NEWS-WEEKLY-5-13-OCT.md` ·
`REPURPOSE-INTEGRATION-2026-10-27.md` · `ACCEPTED-10-LINKS.md/.json` · `HANDOVER-2026-11.md` ·
`RECEIVE-RUN-2026-11-26-five-emails.md` (five live runs, what each table received).

### `new-rules/`

| File | What it is |
|---|---|
| `N-1-logo-gallery.md` | N-1 spec: trigger, match criteria (weighted vs priority vs hybrid), gallery index, MSME questions |
| `N-2-library-update.md` | N-2 spec: library-update classifier, storage, promotion policy C, `emailType`, MSME questions |
| `N-3-report-link.md` | N-3 spec: report hyperlink capture, `meta.json`, link-vs-summarise, engine handoff, MSME questions |
| `N-4-government-summary.md` | N-4 spec: government-summary detection, summary-vs-speech, speech fetch, commentary branch, MSME questions |
| `N-5-contribute-byline.md` | N-5 spec: contribute detection, author/byline, insights category, no repurpose, author-visual ask, MSME questions |
| `N-6-email-link.md` | N-6 spec (built): Gmail `Open email` + `Find in Gmail` links, stored ids, backfill, no MSME question |
| `N-7-chunk-image-rules.md` | N-7 spec: live-pattern chunks/H2/paragraphs/images, engine handoff, MSME questions (engine task, 2026-11-16) |
| `N-8-agent-name.md` | N-8 decision (built): the agent is **AIN**; applied to `editor.html` title + header |
| `N-10-fact-trace.md` | N-10 (built): no invented facts — numbers, quotes, dates/names and low-support sentences traced to the release |

## Flat files at `docs/` root — code reads or writes these by name

**Do not move or rename them** (`D4`, `D39`).

| File | Read/written by |
|---|---|
| `jev-variants.json` | `msme/filtering/filter.py` (Lab source of truth), `filter_service.py` (Lab save/learn) |
| `archive-versions.json` | `filter_service.py` (report keep map) |
| `article-records.json` | `filter_service.py` (`/testfilter/learn`) |
| `artical.json` | `filter_service.py` (Lab default payload) |
| `negative-dataset.json` · `email-dates.json` · `sme-reject-6-10.json` | `archive_layout.build_date_map` (report dates/negatives) |
| `filter-variants-report-10.json` · `filter-variant-separation.json` | `static/testfilter.html` via `/lab/payload` |
| `published-index.json` · `published-dataset.json` | `tools/drive_folder4.py` |
| `gates-def-*.xlsx` (6) | `filter_service.py` `/report/files` + report runs |
| `report-runs.jsonl` | `filter_service.py` report history |
| `FILTER-REPORT-*.xlsx/.csv/.tsv` | written by `filter_service.py`; downloaded by the Report Manager |
| `PROMPT-EVAL-*.md/.json` | written by `tools/prompt_eval.py` |
| `DRIVE-FOLDER-4-*.md/.json` | written by `tools/drive_folder4.py` |
| `jev-way-learning.md` | written by `tools/learn_jev_way.py` |
| `INDEX.md` | this file |

## Rules

- New report outputs land at `docs/` root (the code writes them there) — never move them into a folder.
- `jev-variants.json` is the **source of truth** for Jev wording; edit it through the Jev Lab.
- The Report Manager reads `all_emails/` (date buckets), one version per subject — `decisions/D26.md`.
- Keep `FILTER-LOGIC.md`, `FILTER-REVIEW.md`, `gates-def-*` and `original-gates.xlsx` as variants —
  never reconcile them to the live battery (`decisions/D5.md`).
- This grouping is recorded in `decisions/D39.md`; `todo/✅ T-004.md` is closed.

# System workflow — stage documents

*Reply 2026-11-12 (S17), message 2. Files created: `system workflow/` at the repo root.*

## 1. What was asked and what was built

Asked: read the project, understand the code workflow and the rules for AI, then make a new
folder named **system workflow** with markdown describing the system stage by stage.

Built at `/home/hisham/Desktop/new_div/msme-service/system workflow/`:

| File | Content |
|---|---|
| `README.md` | the whole chain, runtime wiring, what each stage writes, status vocabulary, invariants |
| `01-receive.md` | Gmail → normalize → decide → fetch → select → extract → logo scan → library update / gallery → verify → archive → row → filter → reply |
| `02-filter.md` | 3 critical gates, 11 weighted scores, code routing, ambiguity, rubric versioning |
| `03-repurpose.md` | export → inbox → draft → image select → 23 validation checks → retry/HOLD → build |
| `04-rules-and-guardrails.md` | agent working rules (verify, registers, reply, git, auth, secrets) and the product's AI skill rules |

Every stage file names the proving code path (`file:line`), not just prose.
⭐ Decision — §1: nothing to decide.

## 2. The reading that produced it

- Map and rules: `README.md`, `NOW.md`, `AGENTS.md`, `opencode.json`,
  `.claude/rules/msme-service.md`, `COLLABORATION.md`, `decisions/INDEX.md`, `todo/INDEX.md`.
- Workflow docs: `docs/workflow/CODE-MAP.md`, `WORKFLOW-RECEIVE-TO-PUBLISH.md`,
  `ARCHITECTURE.md` (read as historical).
- Code: `run.py`, `msme/__main__.py`, `msme/combined.py`, `msme/auth.py`,
  `msme/receive/pipeline.py` (all 1730 lines), `msme/filtering/filter.py`,
  `msme/repurpose/repurpose_export.py`, `runner.py`, `engine/{config,scan,llm_step,run,validate}.py`,
  `msme/db.py` (schema head), plus the two engine `SKILL.md` files.

One inconsistency is recorded so a later reader is not misled: `docs/workflow/ARCHITECTURE.md`
still describes the old 6-gate / 8-score battery; the live code is 3 gates / 11 scores
(`filter.py:60,88`). The stage docs follow the code.
⭐ Decision — §2: nothing to decide.

## 3. Verification

- Markdown only: no `.py`, test, register or config file was changed, so `compileall` and the
  unittest suite have nothing new to prove.
- File references were checked against the source while writing; line numbers can drift after
  future edits — the function names are the stable part.
⭐ Decision — §3: nothing to decide.

## Recap

| Item | State |
|---|---|
| New folder | `system workflow/` ✅ |
| Stage documents | 5 markdown files ✅ |
| Code/test changes | none |
| Registers changed | none (no decision or todo touched) |

## What I recommend next

Keep this folder as the *orientation* copy and do not let it drift: the next time a stage changes,
update its file in the same PR that changes the code. If you want, I can add a one-page
`05-data-model.md` with the `article_timeline` acceptance join, or link this folder from
`README.md` so a new session finds it. That is a small follow-up in this session; no compaction
needed.

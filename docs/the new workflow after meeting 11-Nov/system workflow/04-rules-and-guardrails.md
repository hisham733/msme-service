# Rules and guardrails — the system and its AI

*Two different kinds of "AI rules" live here: (A) how an AI session must work on this repo, and
(B) the instructions the product's own AI (the repurpose engine) runs under. They must not be
confused.*

## A. Rules for an AI session working in this repo

Sources (loaded every turn):

| Source | Scope |
|---|---|
| `~/.claude/CLAUDE.md` + `~/.config/opencode/instructions/opencode-rules.md` | every project |
| `AGENTS.md` | this project, every session |
| `opencode.json` → `instructions` | loads `NOW.md` + `.claude/rules/msme-service.md` |
| `.claude/rules/msme-service.md` | the hard project rules |

### The non-negotiables

1. **Verify before asserting.** Run the service or the test; quote the result. A mechanism not
   run is a guess. Standard checks:
   ```bash
   python3 -m compileall -q msme run.py tools tests
   python3 -m unittest discover -s tests -p 'test_*.py'
   curl -s localhost:8899/health
   ```
2. **Registers are the single home.** A decision → `decisions/<id>.md`; open work →
   `todo/<id>.md`. A reply reasons, it never stores. After editing a register:
   `python3 tools/build_register_indexes.py`.
3. **Build and test together.** Every script change names the run that proves it, or says why
   none exists.
4. **File headers are a contract** (D2). Keep the `FILE HEADER` block accurate when a
   website-runtime `.py` changes role, imports or callers.
5. **One entrypoint, one port.** `run.py` → `msme.combined:app` on :8899. A page belongs to the
   app listed in `static/INDEX.md`; change the right one.
6. **Auth boundary.** `combined.py` wraps everything in `auth.AuthGate`. Never add a public path
   without a reason; the allowlist is `msme/auth.py:38-46`; tests in `tests/test_auth.py`.
7. **Repurpose is in-process** (D40). One worker, one article at a time; no external engine and
   no `:8765`.
8. **Secrets and live data stay out of git and replies:** `creds/`, `data/`, `emails/`,
   `all_emails/`, `repurpose_site/`, `.env`. Never print a key or token.

### Reply and session protocol

- Every turn that builds, measures, finds or asks produces a reply file in
  `session-analysis/<YYYY-MM-DD>_S<nn>_<subject>/<n>_<subject>.md`.
- `S<nn>` = the project's working-day number; one folder per calendar day; extra sessions that day
  add `2_…`, `3_…` files inside it.
- Chat is the summary only; the user reads the reply file.
- The reply keeps: numbered sections, one decision per `⭐ Decision — §n` (or "nothing to
  decide"), a recap table, and **What I recommend next** with how to run it.
- **Parking rule** for an off-direction finding: pay/security/evidence or build-blocking → raise
  now; otherwise → a short `parked` todo and one line in the reply.

### Where a fact goes (routing)

| Kind | Destination |
|---|---|
| how the user wants the agent to work | `~/.claude/CLAUDE.md` |
| rules for this project | `AGENTS.md` |
| a business/design decision | `decisions/<id>.md` |
| work not done yet | `todo/<id>.md` |
| what was built | git (commit message carries the decision id) |
| reasoning for one decision | the reply file |
| a fact that would make a new session act wrongly | agent memory (short pointer) |

### Git and collaboration

- Branches `mg/<topic>` (MG) or `hs/<topic>` (partner); never work on `main`; never force-push.
- PR to `main`; CI green (`compileall` + ruff + unittest); one review; squash merge; the author
  merges after approval. Protocol: `COLLABORATION.md`.
- `opencode.json` permissions: edits allowed; `git commit*` allowed; **`git push*` / `git pull*`
  ask first**; `rm *` denied; most other shell commands ask.
- Schema = code: a change is a migration in `msme/db.py` (`CREATE TABLE IF NOT EXISTS` /
  `ALTER TABLE`) plus a test. Never commit the DB file.

### Local skills available to the agent

- `grilling` / `grill-me` — a relentless interview that maps a plan as a decision tree and asks
  the whole current frontier in one round. Use when stress-testing a design.
- `project-workflow-setup` — the T1/T2/T3 project scaffold (trigger: "MG project setup").
- `customize-opencode` — only for opencode's own config.

## B. Rules the product's AI runs under

The repurpose engine sends two `SKILL.md` files as the system prompt
(`engine/llm_step.py:101-107`). The validator then enforces them mechanically — the model is not
trusted.

### `skills/msme-repurpose/SKILL.md`

- **No added facts (D-002).** The release and its supplied media are the only sources. Missing
  context is emitted as a `context opportunity` flag — *what to add · source class · where* —
  never as an invented value.
- **Class selects treatment (D-004/D-006):**
  - *News* → rewrite: title, 25–42-word excerpt with dateline, opening, 3–8 H2s, selected quotes.
  - *Commentary* (an org statement that also describes itself as opinion) → near-verbatim body,
    normalised front-matter, no excerpt/subheaders/blockquotes.
  - *Signed opinion/byline* → news with the byline kept, plus a `[FLAG]`.
- **Quotes** are a selected subset (median 2, max 6, zero allowed), each ending at a sentence
  boundary; the rest become reported speech.
- **Every section says something new** — no repeated paragraph or heading.
- **Categories reuse the site vocabulary**, 1–4, never PILLARS/COLUMN.
- **Images** are chosen by the companion skill, not by the prose model.

### `skills/msme-image-select/SKILL.md`

- **Look at the pixels; a filename is not evidence.** Gather loose images, the folder root, and
  images hidden inside the supplied `.pdf`/`.docx`.
- **Ladder by story type:** product launch → product hero; event → scene photo of that event's
  people; commentary/byline → author portrait; appointment → named person's portrait; event with
  a supplied poster → key visual; statement/data-report/survey/policy → organisation logo.
- **A graph is never the featured image** (D-008); it may sit in-body.
- **Nothing usable → declare an asset** (`kind`, `subject`, `fetch`), never guess and never
  silently hold.
- **Rename:** `<Subject>_<Month>_<Year>_MALAYSIA-SME.ext`; **caption** one factual sentence from
  supplied facts, no editorial notes.

### The enforcement layer

| Rule | Code |
|---|---|
| no new numbers | `validate.py` `NUMBERS_TRACE` (fail) |
| no invented quotes | `QUOTE_TRACE` (fail) |
| no new dates/amounts; names warn | `ENTITY_TRACE` |
| no wholly new sentence | `SENTENCE_SUPPORT` (warn, <20 % overlap) |
| clean body | `NO_CONTACTS_BOILERPLATE` |
| image on disk + rename + caption + valid rung | `FEATURED_*`, `CAPTION_CLEAN`, `FEATURED_RUNG_D008` |
| a document crop is never auto-published | `FEATURED_NOT_A_CROP` |
| bounded retry then human | `engine/run.py:22` |

This is the central design principle: **AI proposes, code disposes.** The same pattern appears
in receive (deterministic image and subject overrides) and filter (the decision is computed in
code from the model's probabilities).

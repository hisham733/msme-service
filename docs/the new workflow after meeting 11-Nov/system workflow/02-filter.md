# Stage 2 — Filter (Jev)

*Takes the extracted article, asks one battery of questions, and routes in code to
ACCEPT / REJECT / EDITOR REVIEW.*
Main code: `msme/filtering/filter.py` (`decide:417`), `msme/filtering/filter_service.py`.

## Where it sits

Filter runs **inside the receive pipeline**, not as a separate service:
`pipeline.py:1644` calls `filter_judge.judge(article)` only when `readyToFilter=true` and
`ENABLE_AUTO_FILTER` is on. A filter error is recorded on the row; it never fails receive.

The same judge is also reachable over HTTP for manual/lab/report use (`POST /filter`,
`/verdicts`, `/lab/ask`, `/testfilter/*`, `/report/*`).

## The battery

```mermaid
flowchart TD
  A[article: subject/from/date/bodyText] --> B[one Jev request]
  B --> C{3 critical gates}
  C -- defect >= threshold --> REJ[REJECT]
  C -- ambiguous --> REV[EDITOR REVIEW]
  C -- clear --> D{11 weighted scores}
  D --> E[weighted = sum good*weight / sum weight * 100]
  E -- >= ACCEPT_THRESHOLD --> ACC[ACCEPT]
  E -- below --> REJ2[REJECT]
  E -- borderline band --> REV2[EDITOR REVIEW]
```

### 3 critical gates (`GATES`, `filter.py:60`)

| Gate | Question (positive form) | Fires when |
|---|---|---|
| `royal_respect` | free of disparagement of the royal institution | defect probability ≥ threshold → REJECT |
| `religious_respect` | free of disrespect/mockery of any religion | defect ≥ threshold → REJECT |
| `racial_respect` | free of racial/ethnic disparagement or incitement | defect ≥ threshold → REJECT |

Gates run **before** the weighted score. A fired gate rejects immediately (`decide:429-440`).
The threshold is editable (default `GATE_THRESHOLD`, 0.85).

### 11 weighted criteria (`SCORES`, `filter.py:88`)

| Criterion | Weight | Asks |
|---|---|---|
| `sme_relevance` | 26 | relevant to SMEs / the business ecosystem |
| `sme_voice_business_updates` | 7 | contributes knowledge/experience to the SME community |
| `commercial_intent` | 10 | genuine development, not a hard sell |
| `substance` | 6 | enough factual material to write without adding facts |
| `source_attribution` | 6 | issuing organisation and speakers identifiable |
| `claims_statistics` | 6 | claims and figures attributed |
| `timeliness` | 4 | current development or still-useful insight |
| `geographic_relevance` | 7 | Malaysia / ASEAN / accessible markets |
| `safety_reputation` | 10 | free of defamatory/discriminatory/unsubstantiated claims |
| `political_advocacy` | 6 | free of campaigning/endorsements/bylined opinion needing review |
| `overall_editorial_test` | 12 | does an SME reader learn something |

Each criterion is phrased as a **positive** question: a high `noul` is good. The code computes
`weighted = 100 * Σ(good × weight) / Σ(weight)` (`filter.py:443-451`), so the denominator is
whatever the live weights sum to — the "96 vs 100" comment in the source is intentional and
**must not be reconciled** (D5).

## Routing and ambiguity

- `ACCEPT` when no gate fires and `weighted ≥ ACCEPT_THRESHOLD` (editable 0–100, default 60).
- `REJECT` when a critical gate fires, or the weighted score is below the cut.
- `EDITOR REVIEW` when a borderline case needs a human.
- `_route_ambiguity` (`:460`): if **LLM assist is off**, an uncertain weak gate or a weighted
  score in the borderline band routes to EDITOR REVIEW — deterministic, never tie-broken by a
  model. If **LLM assist is on**, DeepSeek re-judges only the ambiguous question
  (`assist:491`). Assist never raises; on failure the inputs are returned unchanged.

## Configuration precedence

`Lab > Config > built-in` (see the `filter.py` header). The live truth is `GET /filters.json`.
Every save/restore of the rubric is versioned (`filter_config_versions`), admin-only restore.
`ACCEPT_THRESHOLD` is read fresh on each judgement.

## What is stored

Every result writes a row in `filter_results` linked by `checklist_id`, including:

- `outcome`, `weighted`, `gate`, `gates{}`, `scores{}`, `confidence`, `model`;
- the effective rubric snapshot (`battery`) and `config_hash`;
- the judged article text (capped 12 000 chars) and `article_hash`;
- `input` (subject/from/date/body length) for audit.

That snapshot is what makes the **Filter History** page (`/filter-history.html`) able to show
each version and **re-run** the stored article against the current rubric
(`POST /api/filter/rerun`).

## Why filter results are trustworthy enough to export

- The decision is made in **code** from the returned probabilities, not by the model's prose.
- A critical gate cannot be outvoted by a high weighted score.
- Re-runs are versioned, so an ACCEPT always names the rubric that produced it.
- The repurpose exporter only takes the **latest** version per article and only if it is ACCEPT
  (`repurpose_export.py:43-60`) — an older ACCEPT cannot leak through a newer REJECT.

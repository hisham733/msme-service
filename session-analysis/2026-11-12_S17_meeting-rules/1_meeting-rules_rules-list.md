# 1 — Meeting rules extracted with examples and timestamps

_2026-11-12 (S17)._

## 1. What was produced

`docs/meetings/2026-11-09/MEETING-RULES-2026-11-11.md` — the 11 Nov meeting reduced to **20 numbered
rules (MR-01…MR-20)**, each with:

- a one-line rule,
- the example used in the meeting,
- the transcript time range (`mm:ss`), plus the exact minute of the key detail,
- grouped detail sections (publish/route · logo/media · filter · process),
- two mermaid flows (publish routing, logo ladder),
- a quick timestamp index and an ambiguity list.

Source: `docs/MG_Partner/meeting_11_11.txt` (UTF-16, ~86 min, machine captions).

## 2. Coverage

| Group | Rules | Examples |
|---|---|---|
| Publish/route | MR-01…MR-07, MR-19 | MOE contest link; MATRADE advisory contacts; budget interview exclusion; Oyejin byline; finance-automation attribution |
| Logo/media | MR-08…MR-12, MR-18 | Alpha Story / Fast PR / Roots PR; Life Wave ladder; logo-update email; missing photo |
| Filter | MR-13…MR-17 | BMW luxury; cost-of-living actionability; opinion vs news; 3-category cap; disagreement loop |
| Process | MR-20 | instruction-first training |

## 3. Accuracy caveat

The captions are noisy. Rules are paraphrased from intent; five items are explicitly marked in §7 of
the MD as needing confirmation (the 9%/91% agreement figure, "Zamba whole" rejection briefing, feature
handling, agency names, PDF-vs-video tie-break). Nothing was turned into a decision register entry or
code change.

✅ nothing to decide — documentation-only turn; no build is blocked.

## Recap

| # | Item | State |
|---|---|---|
| 1 | `MEETING-RULES-2026-11-11.md` in `docs/meetings/2026-11-09/` | written |
| 2 | 20 rules + examples + timestamps | done |
| 3 | Ambiguous caption items | flagged (§7 of the MD) |
| 4 | Register/code mapping | not started |

## What I recommend next

Carry on in this session if you want the rules wired into the decision register or the filter rubric;
otherwise the MD stands alone. Start a new session only if the next step is code changes — medium
thinking effort, because the rule-to-code mapping needs the filter config and prompt files in view.

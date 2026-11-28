# 2 — Repurpose validation explained (with two live articles)

_2026-11-11 (S16)._

## 1. What was produced

`docs/repurpose/VALIDATION-EXPLAINED.md` — the validator explained with real results:

- **Example A — `Xendit` (checklist 423), passes all 23 rules:** shows the draft (title, 40-word
  excerpt, 7 headings, categories business/technology, the gallery logo as featured) and each rule's
  actual `detail` (18 numbers traced, 2 quote segments, 1 blockquote, image on disk + `_MALAYSIA-SME`
  rename + caption).
- **Example B — `Tourism` (checklist 409), HOLD:** the one failing rule `NO_CONTACTS_BOILERPLATE`,
  `found: ['phone']`.
- The rules table, where results live (`validation_results`, `run.json`, `db.article_timeline`), and how
  to run the validator.

## 2. Finding — a validator false positive

`NO_CONTACTS_BOILERPLATE` flagged the **date range `2026-2027`** in the Tourism body as a phone number:

```
regex:  \+?\d[\d\s()-]{7,}\d
input:  "Visit Malaysia 2026-2027."
match:  "2026-2027"
```

This held a valid article. **Recommended fix:** count digits, not characters — require **≥9 digits**
(and ignore a pure year range), so `03-1234 5678` still fails but `2026-2027` does not. Not applied yet.

## 3. State

- The MD is a new **untracked** file on the current branch (`hs/partner-handoff-2026-11-11`, already
  pushed, PR #1 open). It is **not** in the PR.
- 297 tests still pass (no code changed).

⭐ Decision — §2: apply the phone-regex fix now (with a test), or leave it documented for later?
Recommended: fix now — it silently holds valid articles.

## Recap

| # | Item | State |
|---|---|---|
| 1 | Validation explainer MD (Xendit + Tourism) | done |
| 2 | False-positive phone/date finding | documented |
| 3 | Regex fix | pending your call |

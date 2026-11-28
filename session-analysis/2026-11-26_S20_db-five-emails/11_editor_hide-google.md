# Google Workspace email removed from the editor

*Reply 2026-11-26 (S20), message 11. Hidden, not deleted.*

## 1. What was done

The editor now skips any message id listed in **`data/editor_hidden.json`**, and that file was seeded
with the Google email:

```json
{"message_ids": ["1a20f9c11b41549c"]}
```

- `/editor.html`: the **Pricing Update** row is gone; the list drops **179 → 178** items.
- **No row was deleted.** Checklist row **431**, its run, trace, links/media, logs and cost entries all
  remain; the checklist page and the “Open email” links still work.
- The file sits beside `data/msme.sqlite3` and is read on every editor request — **safe to edit**; add or
  remove an id and refresh the page. Missing file = hide nothing. The app never writes it.

⭐ Decision — §1: nothing to decide.

## 2. Why hide instead of delete

Deleting a live checklist row is a destructive edit to live data, and the row is honest evidence that
the email arrived and was processed. Hiding also survives a rebuild and is reversible; a delete would
not be. Recorded as **`D52`** (hide list; never delete).

⭐ Decision — §2: nothing to decide.

## 3. Verification

- **Tests:** `331 tests, OK` (was 328; +3 in `tests/test_editor_hidden.py`: hidden item skipped while the
  row stays, missing file hides nothing, blank/unknown ids ignored).
- `compileall` clean.
- Container rebuilt; `/health` ok.
- Live check inside the app: `build_items()` → **178** items, **no** “Pricing Update”; checklist row 431
  still present.

⭐ Decision — §3: nothing to decide.

## 4. Two other Google notices are still visible

These are also automated Google service mail, not press releases:

| Checklist | Message id | Subject |
|---:|---|---|
| 348 | `1a13230a98b80be1` | [Action Required] Mark AI agent OAuth clients as agentic… |
| 351 | `1a11a62acef15a38` | You shared some Google Account data with typesafe.ai |

You asked only for the Pricing Update, so these were left alone. To hide them, add their ids to
`data/editor_hidden.json`:

```json
{"message_ids": ["1a20f9c11b41549c", "1a13230a98b80be1", "1a11a62acef15a38"]}
```

⭐ Decision — §4: hide those two as well, or leave them? Not blocking.

## Recap

| Item | State |
|---|---|
| `data/editor_hidden.json` | created; holds the Google Pricing message id |
| `editor_data.build_items()` | skips hidden ids (list only, no deletion) |
| `D52` | recorded; indexes rebuilt (51 decisions) |
| `data/INDEX.md` · `static/INDEX.md` | document the new runtime file |
| Tests | 331 OK (+3); image rebuilt, health ok |

## What I recommend next

Refresh `/editor.html` — the row should be gone. If the other two Google notices bother you too, say so
(or add the ids above) and they disappear the same way. Thinking effort: none.

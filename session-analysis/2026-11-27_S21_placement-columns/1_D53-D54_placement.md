# S21 · D53/D54 — body images follow the email, placement stored in the DB

**Built:** 2026-11-27 · **Proof:** `python3 -m unittest discover -s tests -p 'test_*.py'` → **344 OK** (8 skipped), `compileall` clean, Docker rebuilt, `/health` ok, live DB migrated.

## 1. `WEB_FETCH_MODE` now gates link media only

`msme/receive/collect.py` no longer wraps `body_urls` in `if web_allowed`; the `body_images`
"skipped" branch at `WEB_FETCH_MODE=off` is gone.

| Source | `off` | `known` / `probe` |
|---|---|---|
| attachments, doc embeds | keep | keep |
| body `<img>` / `html_img` / `css_bg` | **keep** | keep |
| Drive / OneDrive / Box | keep | keep |
| gallery fallback | keep | keep |
| linked web pages | **drop** | keep |
| direct asset links | **drop** | keep |

Labels updated in `static/receive-config.html`, `static/pipeline-config.html`, `msme/config.py`.

⭐ Decision — §1 ✅ nothing to decide (user chose A on 2026-11-27).

## 2. Placement columns on `email_media` and `email_links`

Nine columns added (migration + all writers):

`place_index`, `place_total`, `place_ratio`, `place_zone`, `place_align`,
`place_container`, `place_section`, `place_near_text`, `place_confidence`.

`msme/receive/placement.py` (stdlib `html.parser`) computes them once per run:

- zone: `header` (<.12 or `<header>`) · `top` (<.40) · `middle` (<.62) · `bottom` (<.88) · `footer`
- align: explicit attr/style → nearest cell/row → cell bucket (1/3) → inherited → `center`
- container: `header`/`footer`/`signature`/`table rXcY`/`list item`/`body`
- section: nearest preceding heading; near text: caption/`alt`/adjacent text
- non-body: `linked <source> <url>`, `attachment <file>`, `document <file>`, `gallery fallback`
- all cells in one table row share the row's zone (a 3-column list = one zone, L/C/R align)

Wired through `normalize.collect_images`, `normalize.collect_links`, `collect.Collection.body_place`,
`media_index.build_rows(place_map=…)`, `asset_collect`, `pipeline`, and the four DB writers.

**DB only** — no page, API rendering, export or backfill. Old rows stay `NULL` until a new run.

⭐ Decision — §2 ✅ nothing to decide (DB only, new runs only, 5 zones — all confirmed).

## 3. Verification

| Check | Result |
|---|---|
| `compileall -q msme run.py tools tests` | clean |
| Full unittest | **344 OK**, 8 skipped |
| Docker | image rebuilt, container healthy |
| `/health` | `{"status":"ok",…}` |
| Live DB columns | `email_media` 9/9, `email_links` 9/9 |
| Old rows | `place_*` = NULL (waiting for a new run) |
| End-to-end | `tests/test_placement_pipeline.py` runs the real pipeline against a temp DB: `bodyphoto-1` → header, `bodyphoto-2/3` → `table r1c1/r1c2` left/right; link → near text “Read the report” |

⭐ Decision — §3 ✅ nothing to decide.

```mermaid
flowchart LR
  H[bodyHtml] --> P[placement.py]
  P --> CI[collect_images → scope all]
  P --> CR[collect.run → body_place]
  CR --> MI[media_index → scope picked]
  CI --> DB[(email_media / email_links)]
  MI --> DB
  L[collect_links] --> DB
```

## 4. Recap

| Item | State |
|---|---|
| D53 body images always collected | built, tested |
| D54 placement on images | built, tested |
| D54 placement on links | built, tested |
| UI / backfill / export | not built (by request) |
| Live run populating real rows | not run (offline integration proof instead) |

## What I recommend next

**Carry on in this session** if you want a live email re-run at `WEB_FETCH_MODE=off` to see real
`place_*` values (auto-filter is on, so it may also filter/repurpose that email — say the word and I
will pick a safe one). Otherwise **start a NEW session** for the next build, thinking effort medium:
“Review the D53/D54 diff and confirm `place_*` on one new run.”

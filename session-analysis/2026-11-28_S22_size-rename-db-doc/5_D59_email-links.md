# S22 · D59 — `email_links` cleanup + email/phone placement

**Built:** 2026-11-28 · **Proof:** **356 tests OK** (8 skipped), `compileall` clean, Docker rebuilt,
`/health` ok, live migration verified.

## 1. Column cleanup (D59)

| Column | Action |
|---|---|
| `role` | **renamed → `link_role`** (article/web/internal/drive/tracker/…) |
| `path` | **renamed → `url_path`** (URL path, not a file path) |
| `url` | **dropped** — use `final_url or raw_url` |
| `anchor` | **dropped** — identical to `anchor_text` on every row |
| `is_primary` | **dropped** — only the picked row had 1; `scope='picked'` says it |

Kept: `raw_url`, `final_url`, `scheme`, `host`, `anchor_text`, `context`, `confidence`,
`candidates_json`, the `is_*` flags, `scope`, `place_*`.

Live after migration: **345 rows preserved**, old picked report row keeps its URL in
`raw_url`/`final_url` (copied before `url` was dropped) and gets `link_role='report'`.

## 2. P1 fixed

Plain-text `email`/`phone`/`tel`/`mailto` rows now get `place_zone`, `place_ratio`,
`place_near_text` and `place_align='flow'` via `placement.text_link_place`. Test:
`test_plain_email_and_phone_get_placement`. Old rows keep their NULL/empty placement (no HTML).

## 3. New reference doc

`docs/workflow/EMAIL-LINKS.md` — every column, `link_type`/`link_role`/`source`/`scope`/`place_*`
dictionaries, examples by situation, all vs picked writers/readers, gotchas, queries. Added to
`docs/INDEX.md`.

## 4. Proof

| Check | Result |
|---|---|
| Migration test | legacy `url/anchor/is_primary/role/path` → `link_role`/`url_path`, five gone, URL preserved |
| Full suite | **356 OK** |
| Live columns | final list; no `url/anchor/is_primary/role/path` |
| `primary_links` | `{'report': 'https://wearesocial.com/digital-2027'}` |
| `list_checklist.reportUrl` | returns the report URL |
| Diagram | regenerated with the final `email_links` |

## What I recommend next

Nothing blocking. Commit/push when ready — not committed yet.

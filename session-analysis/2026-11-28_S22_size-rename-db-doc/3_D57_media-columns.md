# S22 · D57 — `email_media` columns trimmed

**Built:** 2026-11-28 · **Proof:** **354 tests OK** (8 skipped), `compileall` clean, Docker rebuilt,
`/health` ok, live migration verified, schema diagram regenerated.

## 1. Changes (D57)

| Column | Action |
|---|---|
| `role` | **renamed to `selection_role`** (`candidate`/`logo`/`featured`) |
| `dims_source` | **dropped** (684/758 rows empty; no reader) |
| `location` | **dropped** (`source` + `place_container` carry it; classifier keeps its parameter) |
| `is_tracking`, `is_signature`, `is_inline` | **dropped** (junk is never stored; inline implied by `cid`/`source`) |
| `cid` | **kept** (traceback to the inline HTML part) |

Live after migration: final 31 columns, **758 rows / 739 distinct stored paths**, `selection_role`
values preserved (`candidate` 48, `logo` 8, empty 702).

## 2. Same bytes — what sha1 does

`docphoto-1.png` and `docphoto-2.png` in checklist 445 have the same `sha1` (`5763a2…`) and point to
one file. The second occurrence is **not lost**: it has its own row, name and placement; it just does
not get a second identical file. Identical bytes = identical image; any difference changes the hash.

## 3. The new reference doc

`docs/workflow/EMAIL-MEDIA.md` — every final column with what it means, why it is needed, who uses it
(editor API, `mediaCount`, reconciliation, audits), the `source`/`selection_role` dictionaries, what
D57 removed and why, same-bytes behaviour and queries. Linked in `docs/INDEX.md`.

## 4. Proof

| Check | Result |
|---|---|
| Migration test | legacy `role/location/is_*/dims_source` → `selection_role`, five gone, value kept |
| Full suite | **354 OK** |
| Live columns | `selection_role` + `cid` present; `role/location/is_*/dims_source` absent |
| Rows | 758 rows / 739 distinct paths (unchanged) |
| Diagram | `database-schema.dot/svg/png` regenerated |

## What I recommend next

**P1** (plain `email`/`phone` link rows still have no `place_*`) is the remaining known gap.
Commit/push when you are ready — this work is not committed yet.

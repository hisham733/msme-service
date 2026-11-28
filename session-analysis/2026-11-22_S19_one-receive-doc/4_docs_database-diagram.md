# Database column map added — every column, every link

*Reply 2026-11-22 (S19), message 4. One small code fix came with it.*

## 1. The diagram you asked for

`docs/workflow/DATABASE.md` now has **§4.1 The full column map**, showing:

- **all 22 tables**, grouped by stage: Receive · Filter · Repurpose · Article timeline (`D46`) · Security/auth;
- **every column with its type** and a **PK** marker;
- **23 links** drawn at the exact columns: solid = an id held in code, dashed = a logical join (the file
  has no foreign keys);
- a legend, and the file links: [SVG](../../docs/workflow/database-schema.svg) · PNG · DOT source.

The picture is generated from the live file, not hand-drawn:

```bash
python3 tools/build_database_diagram.py
# data/msme.sqlite3 (read-only) -> docs/workflow/database-schema.{dot,svg,png}
```

`database-schema.svg` (140 KB, 1,835×3,491 layout) renders inside the page; `database-schema.png`
(2,804×5,333) is there for zooming or sharing. The old 2026-11-11 graph – which predated the `scope`
columns – stays archived; this one replaces it and matches the file today.

⭐ Decision — §1: nothing to decide; this is the map you asked for.

## 2. It cannot silently go stale

- `tools/build_database_diagram.py` reads the schema read-only (`file:…?mode=ro`), writes the DOT,
  then runs Graphviz (`dot` 14.1.2 is installed) for SVG + PNG.
- `tests/test_database_diagram.py` (5 tests) builds a fresh database, then asserts every table and
  every column appears, that PKs are marked, and that **every edge points at a real column**.
- `§13 Changing the schema` now ends with the regenerate step, and the tool is listed in the root
  `INDEX.md` Tools table (now 11 tools).

⭐ Decision — §2: nothing to decide.

## 3. A real gap found while building it

A fresh `init_db()` produced **21** tables, not 22: `pipeline_results` was only created lazily by
`save_pipeline_result` / `list_pipeline_results`. A brand-new database therefore lacked the stage-trace
table until the first receive run.

Fixed: `init_db()` now creates `pipeline_results` eagerly (`CREATE TABLE IF NOT EXISTS`, same shape;
the lazy creations remain harmless). The doc's claim that `init_db()` creates the whole schema is now
true, and a note in §13 records it. No schema change, no data change.

⭐ Decision — §3: nothing to decide; the fix is additive and covered by the suite.

## 4. Verification

| Check | Result |
|---|---|
| Full suite | **317 tests, OK** (8 skipped) — was 312; +5 diagram tests |
| `compileall` | clean (`msme`, `run.py`, `tools`, `tests`) |
| Generated graph | 22 tables, 23 edges, 23 nodes; SVGs 139,869 B, PNG 776,710 B |
| Graphviz warnings | none |
| Doc links | `database-schema.svg/.png/.dot` exist; `DATABASE.md` §4.1 references them |
| Registers | `D50` updated (retention A + column map + eager creation); indexes rebuilt, 49 decisions |

⭐ Decision — §4: nothing to decide.

## 5. Your "keep" is recorded

`D50` now says: **option A** — `delet/old-docs/database/` stays, nothing deleted. Its README also points
out that the *new* `database-schema.*` in `docs/workflow/` is the live one, so the two sets are not
confused.

⭐ Decision — §5: nothing to decide.

## Recap

| Item | State |
|---|---|
| `docs/workflow/DATABASE.md` | §4.1 column map added; §13 regenerate step |
| `docs/workflow/database-schema.{dot,svg,png}` | regenerated from the live file |
| `tools/build_database_diagram.py` | new generator (read-only) |
| `tests/test_database_diagram.py` | new, 5 tests; suite 317 OK |
| `msme/db.py` | `init_db()` creates `pipeline_results` eagerly |
| `INDEX.md` · `docs/INDEX.md` · `D50` · archive README | updated |
| Database archive | kept (your "keep") |

## What I recommend next

Open §4.1 of `DATABASE.md` and start at `checklist`, `email_links` and `email_media` — that is the
publish path; follow the edges to `filter_results` and `repurpose_exports`. If the embedded SVG is too
tall in your viewer, use the PNG. Nothing else is needed here; the remaining open item is still the
`T-059` live email (A now / B later).

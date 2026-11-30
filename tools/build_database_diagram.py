#!/usr/bin/env python3
# =============================================================================
# FILE HEADER
# file    : tools/build_database_diagram.py
# role    : Docs — render the database column map (DOT/SVG/PNG) from the live schema
# owner   : Hisham (human owner) · AI coding sessions may amend under his review
# purpose : read `data/msme.sqlite3` read-only and write
#           docs/workflow/database-schema.{dot,svg,png}: one node per table with every
#           column and its type, grouped by stage, with the id links as edges.
# pages   : the image is embedded in docs/workflow/DATABASE.md
# calls   : config, sqlite3, subprocess (graphviz `dot`), argparse
# called  : developer after a schema change; `python3 tools/build_database_diagram.py`
# amend   : keep the read-only URI; never write the database. Run and check the SVG.
#           Test: python3 -m unittest tests.test_database_diagram -v
# =============================================================================
"""Render the full database column map.

Example:
    python3 tools/build_database_diagram.py
    python3 tools/build_database_diagram.py --db /tmp/msme.sqlite3 --out-dir /tmp --no-render
"""
import argparse
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from msme import config

# Tables shown together, in this order. Any table not listed lands in "Other".
GROUPS = [
    ("Receive", ["runs", "emails", "pipeline_results", "checklist",
                 "email_links", "email_image", "webhook_events", "webhook_messages",
                 "gmail_watch"]),
    ("Filter", ["filter_results", "filter_config_versions"]),
    ("Repurpose", ["repurpose_exports", "repurpose_runs", "repurpose_events"]),
    ("Article timeline (D46)", ["stage_runs", "article_events", "validation_results", "images"]),
    ("Security / auth", ["users", "sessions", "login_attempts", "audit_log"]),
]

# (from_table, from_column, to_table, to_column, logical?)
EDGES = [
    ("runs", "id", "pipeline_results", "run_id", False),
    ("runs", "id", "filter_results", "run_id", False),
    ("checklist", "id", "filter_results", "checklist_id", False),
    ("emails", "message_id", "checklist", "messageId", True),
    ("emails", "message_id", "runs", "email_id", True),
    ("emails", "message_id", "email_links", "message_id", False),
    ("emails", "message_id", "email_image", "message_id", False),
    ("webhook_events", "event_id", "webhook_messages", "event_id", False),
    ("webhook_messages", "message_id", "runs", "email_id", True),
    ("checklist", "id", "stage_runs", "article_id", False),
    ("checklist", "id", "article_events", "article_id", False),
    ("checklist", "id", "validation_results", "article_id", False),
    ("checklist", "id", "images", "article_id", False),
    ("checklist", "id", "repurpose_exports", "checklist_id", False),
    ("checklist", "id", "repurpose_runs", "checklist_id", False),
    ("checklist", "id", "repurpose_events", "article_id", True),
    ("repurpose_exports", "folder", "repurpose_runs", "folder", False),
    ("repurpose_runs", "folder", "repurpose_events", "folder", False),
    ("users", "id", "sessions", "user_id", False),
    ("users", "id", "audit_log", "actor_id", False),
    ("users", "id", "filter_config_versions", "actor_id", False),
    ("filter_config_versions", "id", "filter_config_versions", "restored_from", True),
    ("filter_config_versions", "config_hash", "filter_results", "config_hash", True),
]


def _esc(value):
    """Escape text for a DOT HTML-like label."""
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def read_schema(db_path):
    """Return {table: [{name, type, notnull, default, pk}]} for user tables."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in conn.execute(
            "select name from sqlite_master where type='table' "
            "and name not like 'sqlite_%' order by name")]
        schema = {}
        for table in tables:
            schema[table] = [dict(name=r[1], type=(r[2] or ""), notnull=bool(r[3]),
                                  default=r[4], pk=bool(r[5]))
                             for r in conn.execute(f'pragma table_info("{table}")')]
        return schema
    finally:
        conn.close()


def _node(table, columns):
    rows = [f'<TR><TD BGCOLOR="#dce6f2" COLSPAN="2" ALIGN="LEFT"><B>{_esc(table)}</B></TD></TR>']
    for col in columns:
        kind = (col["type"] or "TEXT").upper()
        if col["pk"]:
            kind += " PK"
        name = _esc(col["name"])
        rows.append(
            f'<TR><TD ALIGN="LEFT" PORT="{name}">{name}</TD>'
            f'<TD ALIGN="LEFT">{_esc(kind)}</TD></TR>')
    label = ("<<TABLE BORDER=\"0\" CELLBORDER=\"1\" CELLSPACING=\"0\" "
             "CELLPADDING=\"3\">" + "".join(rows) + "</TABLE>>")
    return (f'  {table} [shape=plaintext, label={label}];\n')


def build_dot(schema):
    """Return the Graphviz DOT source for one schema dict."""
    placed = {t for _, tables in GROUPS for t in tables}
    groups = list(GROUPS) + [("Other", sorted(set(schema) - placed))]

    out = ["digraph database {",
           '  graph [rankdir=LR, splines=true, nodesep=0.35, ranksep=1.1, '
           'fontname="Helvetica", fontsize=10, bgcolor="white"];',
           '  node [fontname="Helvetica", fontsize=9];',
           '  edge [fontname="Helvetica", fontsize=8, color="#5b6b7f"];']
    for title, tables in groups:
        present = [t for t in tables if t in schema]
        if not present:
            continue
        out.append(f'  subgraph cluster_{title.split()[0].lower()} {{')
        out.append(f'    label="{_esc(title)}"; fontsize=12; fontcolor="#33475b"; '
                   'style="rounded"; color="#b7c4d4";')
        for table in present:
            out.append(_node(table, schema[table]))
        out.append("  }")

    for src, scol, dst, dcol, logical in EDGES:
        if src not in schema or dst not in schema:
            continue
        style = ' style="dashed"' if logical else ' style="solid"'
        out.append(f'  {src}:{scol} -> {dst}:{dcol} '
                   f'[label="{_esc(scol)}",{style}];')

    out.append('  legend [shape=plaintext, fontsize=9, label='
               '"Blue header = table  ·  PK = primary key  ·  '
               'solid edge = id in code  ·  dashed = logical join"];')
    out.append("}")
    return "\n".join(out) + "\n"


def render(dot_path, out_dir):
    """Render SVG and PNG beside the DOT file. Returns the written paths."""
    svg, png = out_dir / "database-schema.svg", out_dir / "database-schema.png"
    subprocess.run(["dot", "-Tsvg", str(dot_path), "-o", str(svg)],
                   check=True, capture_output=True)
    subprocess.run(["dot", "-Tpng", "-Gdpi=110", str(dot_path), "-o", str(png)],
                   check=True, capture_output=True)
    return [svg, png]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the database column map.")
    ap.add_argument("--db", default=config.SQLITE_PATH)
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent
                                             / "docs" / "workflow"))
    ap.add_argument("--no-render", action="store_true",
                    help="write the .dot only (no graphviz call)")
    args = ap.parse_args(argv)

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"error: database not found: {db_path}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    schema = read_schema(db_path)
    dot_path = out_dir / "database-schema.dot"
    dot_path.write_text(build_dot(schema), encoding="utf-8")
    print(f"wrote {dot_path} ({len(schema)} tables, {len(EDGES)} links)")

    if args.no_render:
        return 0
    try:
        written = render(dot_path, out_dir)
    except FileNotFoundError:
        print("error: graphviz `dot` is not installed; wrote the .dot only", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as e:
        print(f"error: dot failed: {e.stderr.decode('utf-8', 'replace')[:400]}", file=sys.stderr)
        return 1
    for path in written:
        print(f"wrote {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

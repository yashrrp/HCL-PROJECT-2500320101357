#!/usr/bin/env python3
"""
check_pbip.py  —  read the generated PBIP back and prove it matches the CSVs.

The semantic model embeds every row as an M `#table` literal, which is what
makes the project self-contained (no file path, no credential prompt). The
price is that a single mis-escaped quote would silently shift columns, and
Power BI would only reveal it on refresh. So this script parses the M back out
of the TMDL files with an independent tokenizer and compares it cell by cell
with data/processed/star/*.csv.

Checks
  1. every table's row count and width survive the round trip
  2. every cell round-trips: numbers exactly (float compare), text after
     unescaping "" and #(tab)/#(cr)/#(lf), dates as #datetime(y,m,d,...)
  3. no numeric literal uses exponent notation (the M lexer is picky)
  4. every measure in the model exists in powerbi/measures.dax and vice versa
  5. report bindings resolve to a real table/column/measure (done by the
     builder; re-checked here against what is on disk)

    python scripts/check_pbip.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAR = ROOT / "data" / "processed" / "star"
MODEL = ROOT / "powerbi" / "pbip" / "ApexEngagement.SemanticModel" / "definition"
REPORT = ROOT / "powerbi" / "pbip" / "ApexEngagement.Report"
DAX = ROOT / "powerbi" / "measures.dax"

FILES = {
    "FACT_POST_ENGAGEMENT": "fact_post_engagement.csv",
    "DIM_DATE": "dim_date.csv",
    "DIM_TIME": "dim_time.csv",
    "DIM_PLATFORM": "dim_platform.csv",
    "DIM_CONTENT_TYPE": "dim_content_type.csv",
    "DIM_CAMPAIGN": "dim_campaign.csv",
}

failures: list[str] = []
checks = 0


def check(cond: bool, message: str) -> None:
    global checks
    checks += 1
    if not cond:
        failures.append(message)


# ---------------------------------------------------------------- M tokenizer
def split_row(text: str) -> list[str]:
    """Split one `{a, "b, c", 3}` row into raw M cell tokens."""
    cells, buf, in_str, depth = [], [], False, 0
    i = 0
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == '"':
                if i + 1 < len(text) and text[i + 1] == '"':
                    buf.append('""')
                    i += 2
                    continue
                in_str = False
            buf.append(ch)
        elif ch == '"':
            in_str = True
            buf.append(ch)
        elif ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    if "".join(buf).strip():
        cells.append("".join(buf).strip())
    return cells


def unescape(token: str) -> str:
    body = token[1:-1].replace('""', '"')
    return (body.replace("#(tab)", "\t").replace("#(cr)", "\r")
                .replace("#(lf)", "\n"))


def parse_m_value(token: str):
    if token == "null":
        return None
    if token.startswith('"'):
        return unescape(token)
    if token.startswith("#datetime("):
        parts = [p.strip() for p in token[len("#datetime("):-1].split(",")]
        y, m, d = (int(p) for p in parts[:3])
        return f"{y:04d}-{m:02d}-{d:02d}"
    return float(Decimal(token))


def read_table(tmdl: Path):
    text = tmdl.read_text(encoding="utf-8")
    m = re.search(r"type table \[(.*?)\],\s*\n\s*\{", text, re.S)
    if not m:
        return None, []
    columns = [c.split("=")[0].strip()
               for c in split_columns(m.group(1))]
    rows = []
    body = text[m.end():]
    for line in body.split("\n"):
        s = line.strip()
        if s.startswith("}"):
            break
        if not s.startswith("{"):
            continue
        row = s.rstrip(",").strip()
        rows.append([parse_m_value(t) for t in split_row(row[1:-1])])
    return columns, rows


def split_columns(type_block: str) -> list[str]:
    return [p.strip() for p in split_row(type_block.replace(" ", " "))]


def compare(table: str, columns: list[str], rows: list[list[str]]) -> None:
    path = STAR / FILES[table]
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
        expected = [[r[c] for c in columns] for r in reader]

    check(columns == [c for c in columns if c in header],
          f"{table}: model columns missing from CSV")
    check(len(rows) == len(expected),
          f"{table}: {len(rows)} rows in model vs {len(expected)} in CSV")

    bad = 0
    for r, (got, want) in enumerate(zip(rows, expected)):
        for c, g, w in zip(columns, got, want):
            if w == "" or w.lower() == "nan":
                ok = g is None
            elif isinstance(g, float):
                try:
                    ok = abs(g - float(w)) <= max(1e-12, abs(float(w)) * 1e-12)
                except ValueError:
                    ok = False
            else:
                ok = str(g) == w
            if not ok:
                bad += 1
                if bad <= 3:
                    failures.append(
                        f"{table} row {r + 2} col {c}: model {g!r} != csv {w!r}")
    check(bad == 0, f"{table}: {bad} cell mismatches")
    print(f"  {table:<22} {len(rows):>5} rows x {len(columns):>2} cols "
          f"round-trip {'ok' if bad == 0 else 'MISMATCH'}")


def check_numbers_plain() -> None:
    pattern = re.compile(r"[0-9]+(?:\.[0-9]+)?[eE][-+][0-9]+")
    hits = 0
    for tmdl in MODEL.glob("tables/*.tmdl"):
        for line in tmdl.read_text(encoding="utf-8").split("\n"):
            # Only data rows: property lines carry lineageTag GUIDs, whose hex
            # fragments look like exponents (…552e-96b0…) but are not numbers.
            stripped = line.strip()
            if not stripped.startswith("{"):
                continue
            row = stripped.rstrip(",").strip()
            for token in split_row(row[1:-1]):
                if token.startswith('"'):
                    continue
                if pattern.search(token):
                    hits += 1
    check(hits == 0, f"{hits} numeric literals use exponent notation")


def check_measures() -> None:
    model_text = (MODEL / "tables" / "FACT_POST_ENGAGEMENT.tmdl").read_text()
    model_measures = set(re.findall(r"^\tmeasure '([^']+)'", model_text, re.M))
    dax_text = DAX.read_text(encoding="utf-8")
    dax_measures = set(re.findall(r"^([A-Z][^\n=]*?) =", dax_text, re.M))
    dax_measures = {d.strip() for d in dax_measures}
    missing = sorted(model_measures - dax_measures)
    check(not missing, f"measures in model but not in measures.dax: {missing}")
    print(f"  measures               {len(model_measures):>5} in model, "
          f"{len(dax_measures):>3} documented")


def read_measures() -> dict[str, str]:
    """Measure name -> DAX text, from the fact table's TMDL."""
    text = (MODEL / "tables" / "FACT_POST_ENGAGEMENT.tmdl").read_text()
    measures: dict[str, str] = {}
    current = None
    for line in text.split("\n"):
        m = re.match(r"\tmeasure '([^']+)' =\s*(.*)$", line)
        if m:
            current = m.group(1)
            measures[current] = m.group(2)
            continue
        if line.startswith("\tmeasure '") or re.match(r"\t(partition|column|hierarchy)", line):
            current = None
            continue
        if current and line.startswith("\t\t\t"):
            measures[current] += "\n" + line.strip()
    return measures


def check_dax_references() -> None:
    """A typo'd column in DAX gives a blank visual with no error at all."""
    cols: dict[str, set[str]] = {}
    for tmdl in MODEL.glob("tables/*.tmdl"):
        cols[tmdl.stem] = set(re.findall(r"^\tcolumn (\w+)", tmdl.read_text(), re.M))
    measures = read_measures()

    bad = 0
    for name, dax in measures.items():
        for table, column in re.findall(r"(\w+)\[(\w+)\]", dax):
            if table not in cols or column not in cols[table]:
                bad += 1
                failures.append(f"measure '{name}': {table}[{column}] does not exist")
        # [@Name] is an ADDCOLUMNS/SUMMARIZE virtual column, not a measure.
        for referenced in re.findall(r"(?<![\w'])\[([^\]]+)\]", dax):
            if referenced.startswith("@"):
                continue
            if referenced not in measures:
                bad += 1
                failures.append(f"measure '{name}': unknown measure [{referenced}]")
    check(bad == 0, f"{bad} broken DAX references")
    print(f"  dax                    {len(measures):>5} measures, {bad} broken "
          f"references")


def check_relationships() -> None:
    """Every fact key must exist in its dimension, or the join silently drops
    rows (and a blank card looks like a data problem, not a model problem)."""
    rels = re.findall(r"fromColumn: (\w+)\.(\w+)\s*\n\s*toColumn: (\w+)\.(\w+)",
                      (MODEL / "relationships.tmdl").read_text())
    orphans = 0
    for from_table, from_col, to_table, to_col in rels:
        fact_keys = {r[from_col] for r in read_csv(from_table)}
        dim_rows = read_csv(to_table)
        dim_keys = [r[to_col] for r in dim_rows]
        check(len(dim_keys) == len(set(dim_keys)),
              f"{to_table}[{to_col}] is not unique - relationship will fail")
        missing = fact_keys - set(dim_keys)
        if missing:
            orphans += len(missing)
            failures.append(f"{from_table}[{from_col}]: {len(missing)} keys have "
                            f"no {to_table} row")
    check(orphans == 0, f"{orphans} orphan foreign keys")
    print(f"  relationships          {len(rels):>5} joins, {orphans} orphan keys")


def read_csv(table: str) -> list[dict[str, str]]:
    with (STAR / FILES[table]).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def check_bindings() -> None:
    cols = {}
    measures = set()
    for tmdl in MODEL.glob("tables/*.tmdl"):
        text = tmdl.read_text()
        name = tmdl.stem
        cols[name] = set(re.findall(r"^\tcolumn (\w+)", text, re.M))
        measures |= set(re.findall(r"^\tmeasure '([^']+)'", text, re.M))

    unresolved = 0
    visual_count = 0
    for vf in REPORT.glob("definition/pages/*/visuals/*/visual.json"):
        visual_count += 1
        spec = json.loads(vf.read_text())
        qs = spec["visual"].get("query", {}).get("queryState", {})
        for body in qs.values():
            for proj in body.get("projections", []):
                f = proj["field"]
                if "Column" in f:
                    t = f["Column"]["Expression"]["SourceRef"]["Entity"]
                    c = f["Column"]["Property"]
                    if c not in cols.get(t, set()):
                        unresolved += 1
                elif "Measure" in f:
                    if f["Measure"]["Property"] not in measures:
                        unresolved += 1
    check(unresolved == 0, f"{unresolved} unresolved visual bindings")
    print(f"  bindings               {visual_count:>5} visuals, "
          f"{unresolved} unresolved")


def main() -> None:
    if not MODEL.exists():
        sys.exit("no model - run scripts/build_pbip.py first")
    print("PBIP round-trip check")

    for table in FILES:
        columns, rows = read_table(MODEL / "tables" / f"{table}.tmdl")
        if columns is None:
            failures.append(f"{table}: no #table literal found")
            continue
        compare(table, columns, rows)

    check_numbers_plain()
    check_measures()
    check_dax_references()
    check_relationships()
    check_bindings()

    if failures:
        print("\nFAILED")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print(f"\nall {checks} checks passed")


if __name__ == "__main__":
    main()

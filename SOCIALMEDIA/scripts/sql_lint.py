#!/usr/bin/env python3
"""
Syntax-check the Oracle scripts with sqlglot.

SQL*Plus directives (SET DEFINE OFF, PROMPT, COLUMN ...) are not SQL and PL/SQL
package bodies are only partially supported by sqlglot, so the linter:
  * strips -- comments and block comments (an apostrophe in prose would
    otherwise start a string literal and poison the parse),
  * drops SQL*Plus command lines and statement terminators,
  * parses every remaining statement as Oracle SQL,
  * reports PL/SQL blocks as SKIPPED rather than pretending they passed.

Run:  .venv/bin/python scripts/sql_lint.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import sqlglot

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"

SQLPLUS_LINE = re.compile(
    r"^\s*(SET|COLUMN|PROMPT|SPOOL|WHENEVER|DEFINE|ACCEPT|SHOW|TTITLE|BTITLE|BREAK|COMPUTE|@|@@)\b",
    re.IGNORECASE,
)
PLSQL_START = re.compile(r"^\s*(BEGIN|DECLARE|CREATE\s+(OR\s+REPLACE\s+)?PACKAGE)", re.IGNORECASE)


def strip_noise(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.DOTALL)
    text = re.sub(r"--[^\n]*", "", text)
    # Anonymous PL/SQL blocks (BEGIN ... END; /) are not SQL statements; remove
    # them whole so the semicolons inside cannot be mistaken for terminators.
    text = re.sub(r"\bBEGIN\b.*?\bEND;\s*\n?/", "", text, flags=re.DOTALL)
    kept = []
    for line in text.splitlines():
        if SQLPLUS_LINE.match(line) or line.strip() == "/":
            continue
        kept.append(line)
    return "\n".join(kept)


def main() -> int:
    failures = 0
    validated = 0
    skipped = 0
    for path in sorted(SQL_DIR.glob("*.sql")):
        source = path.read_text()
        if "CREATE OR REPLACE PACKAGE" in source:
            # sqlglot has no PL/SQL grammar; claiming this file passed would be
            # a false green, so it is reported as not machine-validated.
            skipped += 1
            print(f"SKIP  {path.name}: PL/SQL package — requires Oracle to compile, not linted")
            continue
        cleaned = strip_noise(source)
        statements = [s.strip() for s in cleaned.split(";") if s.strip()]
        for stmt in statements:
            head = stmt[:90].replace("\n", " ")
            if PLSQL_START.match(stmt):
                skipped += 1
                print(f"SKIP  {path.name}: {head}...")
                continue
            # A trailing ')' from a split PL/SQL block is not a statement.
            if stmt in {")", "(", "END"}:
                skipped += 1
                continue
            try:
                sqlglot.parse(stmt, read="oracle")
                validated += 1
            except Exception as exc:  # noqa: BLE001 - report, never swallow silently
                failures += 1
                print(f"FAIL  {path.name}: {head}...")
                print(f"      {str(exc).splitlines()[0][:200]}")
    print(f"\n{validated} SQL statements parsed, {skipped} PL/SQL/SQL*Plus constructs skipped, "
          f"{failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

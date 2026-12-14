#!/usr/bin/env bash
# =============================================================================
#  Social Media Engagement Analysis — full pipeline
#
#  Regenerates the seeded source, cleans it, rebuilds the star schema and
#  reports, then runs the acceptance harness and the SQL syntax check.
#  Any failure stops the run and exits non-zero.
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")/.."

PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "error: $PY not found. Create the venv first:" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install pandas numpy sqlglot" >&2
  exit 1
fi

echo "== 1/4  generating raw export (seed 20261207)"
"$PY" scripts/generate_raw_data.py

echo "== 2/4  cleaning, modelling, reporting"
"$PY" scripts/clean_data.py

echo "== 3/4  verifying acceptance criteria"
"$PY" scripts/verify_kpis.py

echo "== 4/4  linting Oracle SQL"
"$PY" scripts/sql_lint.py

echo
echo "done - open the dashboard with:  python3 -m http.server 3000"
echo "      then browse to http://localhost:3000/"

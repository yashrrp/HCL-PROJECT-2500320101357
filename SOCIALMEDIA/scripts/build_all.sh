#!/usr/bin/env bash
# =============================================================================
#  Build every deliverable from scratch.
#
#    1. seeded raw export          2. cleaning + star schema + reports
#    3. 22-check verification      4. Oracle SQL syntax check
#    5. 9-page PDF report pack     6. captioned demo video
#    7. executed Jupyter notebook  8. Power BI project (PBIP) + its checks
#
#  Requires the analysis extras: pandas numpy sqlglot matplotlib imageio
#  imageio-ffmpeg jupytext nbformat nbclient ipykernel pypdf
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")/.."
PY=".venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "error: $PY not found. Create it first:" >&2
  echo "  python3 -m venv .venv && .venv/bin/pip install pandas numpy sqlglot \\" >&2
  echo "    matplotlib imageio imageio-ffmpeg jupytext nbformat nbclient ipykernel pypdf" >&2
  exit 1
fi

echo "== data pipeline + verification"
./scripts/run_all.sh

echo "== PDF report pack"
"$PY" scripts/build_report_pdf.py

echo "== demo video"
"$PY" scripts/build_demo_video.py

echo "== notebook (executed)"
"$PY" -m ipykernel install --sys-prefix --name apex-venv --display-name "Apex Analysis" >/dev/null
JUPYTER_PATH="$PWD/.venv/share/jupyter" "$PY" scripts/build_notebook.py

echo "== Power BI project (PBIP)"
"$PY" scripts/build_pbip.py
"$PY" scripts/check_pbip.py

echo
echo "all deliverables rebuilt:"
echo "  reports/Apex_Media_Engagement_Report.pdf"
echo "  demo/engagement_demo.mp4"
echo "  notebooks/01_engagement_eda.ipynb"
echo "  powerbi/pbip/ApexEngagement.pbip"

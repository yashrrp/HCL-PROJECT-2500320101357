#!/usr/bin/env python3
"""
Execute notebooks/engagement_eda.py and publish it as 01_engagement_eda.ipynb
with outputs and figures embedded.

The notebook is a real artefact, not a rendered script: it runs against the
project's cleaned data with its own kernel, and the final cell asserts that its
numbers agree with reports/kpi_metrics.json.

Run:  JUPYTER_PATH="$PWD/.venv/share/jupyter" .venv/bin/python scripts/build_notebook.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import jupytext
import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "notebooks" / "engagement_eda.py"
OUTPUT = ROOT / "notebooks" / "01_engagement_eda.ipynb"
KERNEL = "apex-venv"


def main() -> int:
    nb = jupytext.read(SOURCE)
    nb.metadata["kernelspec"] = {
        "name": KERNEL,
        "display_name": "Apex Analysis (.venv)",
        "language": "python",
    }
    client = NotebookClient(
        nb,
        timeout=300,
        kernel_name=KERNEL,
        allow_errors=False,
        resources={"metadata": {"path": str(ROOT)}},
    )
    nb = client.execute()

    nbformat.validate(nb)
    nbformat.write(nb, OUTPUT)

    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    with_output = [c for c in code_cells if c.get("outputs")]
    images = sum(
        1
        for c in code_cells
        for o in c.get("outputs", [])
        if o.get("output_type") == "display_data" and "image/png" in o.get("data", {})
    )
    errors = [
        o
        for c in code_cells
        for o in c.get("outputs", [])
        if o.get("output_type") == "error"
    ]
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    print(f"  cells: {len(nb.cells)} ({len(code_cells)} code, {len(nb.cells) - len(code_cells)} markdown)")
    print(f"  code cells with output: {len(with_output)}/{len(code_cells)}")
    print(f"  embedded figures: {images}")
    print(f"  error outputs: {len(errors)}")
    return 1 if errors or images == 0 else 0


if __name__ == "__main__":
    sys.exit(main())

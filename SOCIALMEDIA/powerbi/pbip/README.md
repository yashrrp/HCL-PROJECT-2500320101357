# ApexEngagement — the Power BI project

This folder is a **Power BI Project (PBIP)**: the dashboard in Power BI's open,
text-based source format. It is the thing the brief's `.pbix` is made of, and it
opens directly in Power BI Desktop.

```
ApexEngagement.pbip                     project pointer
ApexEngagement.SemanticModel/           the model   (TMDL)
ApexEngagement.Report/                  the report  (PBIR)
```

## Open it

The native report is already included as `ApexEngagement.pbix`. Open that file
directly in Power BI Desktop for the ready-to-view dashboard.

The editable source project is `ApexEngagement.pbip`. To inspect or edit the
source, open it from Power BI Desktop using **File → Open**. You do not need to
configure an external data source or enter database credentials: the model's
rows are embedded as M `#table` literals.

The included PBIX was opened in Power BI Desktop on 8 Dec 2026, and the project
owner confirmed all four pages were working.

If Desktop is older than the schema versions above, it reports a version error
rather than opening; re-scaffold with the CLI (`--offline`) or open the model in
Tabular Editor, which reads TMDL directly.

## What is in it

| | |
|---|---|
| Tables | `FACT_POST_ENGAGEMENT` (4,185 rows × 28 cols) + `DIM_DATE` (699), `DIM_TIME`, `DIM_PLATFORM`, `DIM_CONTENT_TYPE`, `DIM_CAMPAIGN` |
| Relationships | 5, all many → one, single direction; `DIM_DATE` marked as the date table |
| Measures | 18 — `Pooled ER %`, `Organic ER %`, `Viral Reach Share %`, `Best Posting Day`, `Best Posting Hour`, `Content Types Ranked`, `Data Quality Flag`, … |
| Pages | 4 — Overview, Content, Schedule, Posts |
| Visuals | 31 — KPI cards, 6 charts, 3 tables, 1 matrix (weekday × hour), 3 slicers, 2 title blocks |
| Interactions | Platform / content / campaign slicers; drill hierarchy Year → Quarter → Month on the trend chart; the weekday × hour matrix expands by hour |

Every measure follows the project's one rule: a rate is a ratio of sums, never an
average of rates, and `DIVIDE()` returns blank (not 0%) when a post has no views.
The definitions are the same ones in [`../measures.dax`](../measures.dax).

## Regenerate

```bash
.venv/bin/python scripts/build_pbip.py     # model + report from data/processed/star
.venv/bin/python scripts/check_pbip.py     # round-trip the embedded data
npx --yes @microsoft/powerbi-report-authoring-cli validate powerbi/pbip/ApexEngagement.Report
```

`build_pbip.py` writes the model and every page/visual; the project shell
(`.pbip`, `.platform`, `definition.pbir`, `version.json`, `report.json`,
`pages.json`) was produced once by Microsoft's `scaffold` command, not by hand,
so the schema URLs and base theme are the real ones.

`check_pbip.py` re-parses the M literals with its own tokenizer and compares
every cell with the CSVs — 4,185 × 28 cells, plus the dimensions — so a
mis-escaped quote cannot hide until refresh. It also asserts every visual
binding resolves to a real column or measure.

## Limits, stated plainly

The model and report were **generated and validated here** (Microsoft's PBIR
validator: 0 errors, 0 warnings; the round-trip check: all cells match) but they
were **not opened in Power BI Desktop**, which needs Windows. Validation covers
schema, structure, role bindings, formatting properties, layout bounds and
references; it cannot prove Desktop renders every visual, because rendering
needs Desktop.

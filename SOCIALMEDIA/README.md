# Social Media Engagement Analysis — Apex Arena Media

Post-level engagement analysis for a sports and entertainment publisher across four
channels (YouTube, Instagram, TikTok, X). **23 months, 4,269 raw rows, 4,185 analysed
posts, 317.65M views, 32.17M engagements.**

The project answers three questions a content lead actually asks:

1. **Is engagement growing?** Pooled ER moved 9.20% → 9.63% over 23 months (+0.43 pp) — flat inside the noise.
2. **What content earns engagement per view?** Meme & Reaction 13.83% vs Match Preview 6.00%.
3. **When should we post?** Sunday 10.28%, 21:00 9.95%, with viral outliers excluded from the ranking.

Everything below is produced and in the repository: data, code, database scripts,
dashboard, a 9-page PDF pack, a 61-second demo video and an executed notebook.

---

## Open these first

| Artefact | Path | What it is |
|---|---|---|
| **Power BI dashboard** | [`powerbi/pbip/ApexEngagement.pbix`](powerbi/pbip/ApexEngagement.pbix) | Native Power BI report; open directly in Power BI Desktop (4 pages confirmed working) |
| **Interactive browser dashboard** | [`dashboard/index.html`](dashboard/index.html) | Slicers, cross-filtering, drill-down. Run `python3 -m http.server 3000` and open `http://localhost:3000` |
| **PDF report pack** | [`reports/Apex_Media_Engagement_Report.pdf`](reports/Apex_Media_Engagement_Report.pdf) | 9 A4 pages: summary, trend, platform, content, schedule, viral, data quality, method |
| **Demo video** | [`demo/engagement_demo.mp4`](demo/engagement_demo.mp4) | 61 s, 1280×720, captioned walkthrough (silent) |
| **Notebook** | [`notebooks/01_engagement_eda.ipynb`](notebooks/01_engagement_eda.ipynb) | Executed EDA with 5 charts and a parity assertion against the KPI file |
| **Insights summary** | [`docs/03_insights_summary.md`](docs/03_insights_summary.md) | 8 findings, each with evidence, action and stated caveat |
| **Data-quality report** | [`reports/data_quality_report.md`](reports/data_quality_report.md) | 14 issue classes, quarantine register, volume reconciliation |
| **Verification** | [`reports/verification_report.md`](reports/verification_report.md) | 22 checks, all passing |

---

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install pandas numpy sqlglot matplotlib imageio imageio-ffmpeg \
                      jupytext nbformat nbclient ipykernel pypdf
./scripts/build_all.sh        # data → clean → verify → lint → PDF → video → notebook
python3 -m http.server 3000   # then open http://localhost:3000
```

`build_all.sh` is deterministic (seed `20261207`) and takes about two minutes. It
regenerates the data and supporting artefacts; the included Power BI PBIX is a
Desktop-generated deliverable and is not overwritten by this script.

Individual builds: `scripts/run_all.sh` (data only), `scripts/build_report_pdf.py`,
`scripts/build_demo_video.py`, `scripts/build_notebook.py`.

---

## Results at a glance

| KPI | Value | Note |
|---|---|---|
| Posts analysed | 4,185 | of 4,269 raw rows; 72 quarantined, 12 duplicate rows removed |
| Total views | 317,651,385 | all published reach |
| Total engagements | 32,166,020 | likes + comments + shares + saves |
| Pooled ER (all reach) | **10.13%** | Σ engagements ÷ Σ views |
| Pooled ER (organic) | 9.44% | viral outliers excluded |
| Median post ER | 6.76% | the skew check next to the pooled rate |
| Viral posts | 10 (0.24%) | 44.94M views = **14.15% of all reach** |
| Best posting day | **Sunday** | 10.28% vs Monday 8.50% (+1.78 pp) |
| Best posting hour | **21:00** | 9.95% vs 10:00 8.12% |
| Top content type | **Meme & Reaction** | 13.83% organic ER, 607 posts |
| Weakest content type | Match Preview | 6.00% organic ER, 627 posts |
| Amplification rate | 0.84% | shares ÷ views |
| Follower conversion | 0.11% | 301,038 new followers ÷ views |

---

## Deliverables (mapped to the project brief)

| # | Brief requirement | Delivered as |
|---|---|---|
| 1 | Problem statement and KPI definitions | [`docs/01_problem_statement_and_kpis.md`](docs/01_problem_statement_and_kpis.md) |
| 2 | ER or star-schema diagram | [`docs/02_star_schema_and_er.md`](docs/02_star_schema_and_er.md) — Mermaid ER + ASCII star + table specs |
| 3 | Python cleaning script/notebook | [`scripts/clean_data.py`](scripts/clean_data.py), plus the executed [`notebooks/01_engagement_eda.ipynb`](notebooks/01_engagement_eda.ipynb) and the seeded source [`scripts/generate_raw_data.py`](scripts/generate_raw_data.py) |
| 4 | Oracle SQL scripts (DDL, load, queries, views) | `sql/01_schema.sql`, `sql/02a–02d*.ctl` + `sql/02_load_instructions.md`, `sql/03_analysis_queries.sql` (15 queries), `sql/04_views.sql` (7 views), `sql/05_plsql.sql` |
| 5 | Power BI dashboard with slicers and drill-down | **Native Power BI file included:** [`powerbi/pbip/ApexEngagement.pbix`](powerbi/pbip/ApexEngagement.pbix), plus the editable PBIP source in the same folder. The model has 6 tables, 5 relationships, 18 DAX measures, 4 pages and 31 visuals. The PBIX was opened in Power BI Desktop by the project owner; all four report pages were confirmed working. Also reviewable: [`dashboard/index.html`](dashboard/index.html) and the 9-page [`reports/Apex_Media_Engagement_Report.pdf`](reports/Apex_Media_Engagement_Report.pdf). |
| 6 | Data-quality report | [`reports/data_quality_report.md`](reports/data_quality_report.md) |
| 7 | Insights summary | [`docs/03_insights_summary.md`](docs/03_insights_summary.md) |
| 8 | README | this file |
| 9 | GitHub repository | local git repo + [`dist/apex-media-engagement.bundle`](dist/apex-media-engagement.bundle), a full portable clone. Push it to your own remote with three commands (§ Publishing) |
| 10 | Demo video | [`demo/engagement_demo.mp4`](demo/engagement_demo.mp4) + [`docs/04_demo_video_script.md`](docs/04_demo_video_script.md) |

---

## Repository layout

```
.
├── data/
│   ├── raw/posts_raw.csv              # seeded, deliberately messy source (4,269 × 17)
│   └── processed/
│       ├── posts_clean.csv            # 4,185 analysed posts, every derived KPI
│       ├── rejected_posts.csv         # full quarantine register
│       └── star/                      # Power BI / SQL*Loader import files
│           ├── fact_post_engagement.csv   (4,185 rows)
│           ├── dim_date.csv               (699 rows, one per calendar day)
│           ├── dim_time.csv               (13 hours)
│           ├── dim_platform.csv           (5)
│           ├── dim_content_type.csv       (8)
│           ├── dim_campaign.csv           (5)
│           └── rejected_post_etl.csv      (72)
├── scripts/
│   ├── run_all.sh             # data pipeline + verification + SQL lint
│   ├── build_all.sh           # everything, including PDF, video, notebook
│   ├── generate_raw_data.py   # seeded generator with injected defects
│   ├── clean_data.py          # cleaning + star schema + DQ report + payload
│   ├── verify_kpis.py         # 22 independent acceptance checks
│   ├── sql_lint.py            # Oracle SQL syntax check (sqlglot)
│   ├── build_report_pdf.py    # 9-page PDF pack (matplotlib)
│   ├── build_demo_video.py    # captioned MP4 walkthrough
│   ├── build_notebook.py      # executes and publishes the notebook
│   └── _viz.py                # shared chart styling
├── sql/                       # Oracle 19c: DDL, SQL*Loader, queries, views, PL/SQL
├── powerbi/                   # PBIP project (model + report), DAX, theme, guide
│   └── pbip/                  # ApexEngagement.pbip — open, refresh, Save As .pbix
├── dashboard/                 # dependency-free interactive dashboard + payload
├── notebooks/                 # executed EDA (.ipynb) + source (.py)
├── demo/                      # MP4 walkthrough + poster frame
├── docs/                      # problem statement, schema, insights, video document
├── reports/                   # generated: data quality, KPIs, verification, PDF pack
└── dist/                      # git bundle of the repository
```

---

## Data provenance

There is no download step. `data/raw/posts_raw.csv` is **synthetic**, produced by
`scripts/generate_raw_data.py` from a fixed seed. That is deliberate: the brief's
test cases (zero views, deleted posts, viral outliers) need to be *known* to be
present so the handling can be proved. A public Kaggle export cannot demonstrate
that a rule fired — only that it did not crash.

The generator encodes realistic behaviour — platform-specific reach and ER bands,
weekend and evening engagement lift, campaigns, content-type differences — then
injects the defects on top. Every defect appears in the data-quality report with a count.

**To swap in a real dataset** (e.g. a YouTube trending export), keep the raw column
names and extend the maps in `scripts/clean_data.py` (`PLATFORM_MAP`,
`CONTENT_MAP`, `DATE_FORMATS`). Nothing downstream assumes the generator exists;
the pipeline reads only `data/raw/posts_raw.csv`.

---

## Oracle setup

```bash
sqlplus user/pass@//host:1521/service @sql/01_schema.sql
sqlldr userid=user/pass@//host:1521/service control=sql/02a_load_staging.ctl
sqlldr userid=user/pass@//host:1521/service control=sql/02b_load_dimensions.ctl
sqlldr userid=user/pass@//host:1521/service control=sql/02c_load_fact.ctl
sqlldr userid=user/pass@//host:1521/service control=sql/02d_load_rejected.ctl
sqlplus user/pass@//host:1521/service @sql/04_views.sql
sqlplus user/pass@//host:1521/service @sql/05_plsql.sql
```

Full detail, directory objects, expected smoke-test values and common loader
failures: [`sql/02_load_instructions.md`](sql/02_load_instructions.md). The fact
table enforces the KPI invariants in the schema (`ck_fact_er_band`,
`ck_fact_er_requires_views`), so a bad load fails loudly rather than publishing a
200% engagement rate.

### Execution evidence (verified 8 Dec 2026)

The project SQL was executed in Oracle AI Database 26ai Free, PDB `FREEPDB1`,
using the `SYSTEM` schema. The final audit confirmed 4,269 staging rows, 4,185
fact rows, 72 rejected rows, and the expected 699/13/5/8/5 rows across the five
dimensions. All seven project views returned data. `PKG_ENGAGEMENT` and its
package body were `VALID`; the invalid-object and compilation-error checks
returned no rows. `PKG_ENGAGEMENT.P_REFRESH_SUMMARY` populated
`POST_ENGAGEMENT_SUMMARY` with 56 rows: PLATFORM 5, CONTENT 8, DOW 7, HOUR 13,
and MONTH 23. Re-run the reproducible audit with
[`sql/06_final_audit.sql`](sql/06_final_audit.sql); the captured results are
summarized in [`reports/oracle_execution_audit.md`](reports/oracle_execution_audit.md).

---

## Dashboard

`dashboard/index.html` is a dependency-free single page (no build step, no CDN, no
framework). It reads `dashboard/payload.json` (4,185 post-level rows, ~600 KB) and
aggregates in the browser, so every slicer and drill-down is live.

- **Slicers:** platform (multi), content type (multi), year, cohort (all / organic / viral).
- **Cross-filtering:** click a platform or content bar to filter the page; click again to clear.
- **Drill-down:** click any heatmap cell to list the posts published in that weekday/hour slot; click a table row for the full post record.
- **Schedule safety:** the heatmap always excludes viral posts, with the reason printed on the card.

---

## Verification

```bash
.venv/bin/python scripts/verify_kpis.py   # exits non-zero on any failure
```

22 checks, independently re-derived (the harness re-reads the fact table and raw
counters rather than calling pipeline functions). Latest run: **22/22 passed.**

| Group | What it proves |
|---|---|
| A | ER formula reproduces on sampled posts; zero-view posts carry NULL, not 0% |
| B | Best day and hour re-derive independently and beat the worst slot by a real margin |
| C | Top-3 content types agree; every named type is ranked |
| D | Raw = deduped + duplicates; deduped = fact + rejected; no duplicate keys |
| E | Zero views, deleted posts and viral posts are all present and handled |
| F | ER within 0–100, no rate without a denominator, no engagement > views, no negatives, FKs resolve, `DIM_DATE` is one row per day |
| G | SQL layer reproduces the Python platform ER (max delta 0.000038 pp) and headline |

Artefacts are checked too, not just the data:

| Artefact | Check performed | Result |
|---|---|---|
| PDF pack | 9 pages, text extracted per page, every page inspected as an image during layout review | 9/9 pages, no clipped or overlapping content |
| Demo video | decoded end to end with ffmpeg and re-read frame by frame | 732 frames, 1280×720, 61.0 s, exit 0 |
| Notebook | executed with a real kernel; final cell asserts parity with `kpi_metrics.json` | 10/10 code cells with output, 5 figures, 0 errors |
| Dashboard | jsdom smoke test against the real payload: panels render, a slicer changes the KPIs, drill-down returns posts | pass |

`scripts/sql_lint.py` syntax-checks 40 SQL statements across the Oracle scripts
(0 failures) and reports the PL/SQL package as *not machine-validated* rather than
pretending it passed.

---

## Power BI Desktop deliverable

The native Power BI binary is included in the project:

- [`powerbi/pbip/ApexEngagement.pbix`](powerbi/pbip/ApexEngagement.pbix) — open this
  file directly in Power BI Desktop.
- [`powerbi/pbip/ApexEngagement.pbip`](powerbi/pbip/ApexEngagement.pbip) — editable
  Power BI Project source (report + semantic model).
- Model: 6 tables, 5 relationships, `DIM_DATE` marked as date table, 18 measures.
- Data is embedded as M literals — no CSV path or credential prompt is required
  to open the delivered report.
- Report: 4 pages (Overview, Content, Schedule, Posts), 31 visuals, slicers,
  Year → Quarter → Month drill hierarchy and weekday × hour matrix.

**Desktop verification:** the included `.pbix` was opened in Power BI Desktop on
8 Dec 2026. The project owner confirmed all four report pages were working.
The PBIP source remains available for inspection and future editing. Structural
validation and the embedded-data round-trip checks are documented in the build
files and [`powerbi/pbip/README.md`](powerbi/pbip/README.md).

[`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) documents alternative builds
from CSVs or Oracle, and [`powerbi/measures.dax`](powerbi/measures.dax) contains
the wider DAX measure library.

---

## What was and was not executed

Stated plainly, because a submission that overclaims is worse than one with known gaps.

| Item | Status |
|---|---|
| Data generation, cleaning, star schema, DQ report, dashboard payload | **Executed** — deterministic, reproducible |
| KPI verification (22 checks) | **Executed** — 22/22 pass, exit code 0 |
| SQLite mirror of the SQL analytical logic | **Executed** — checks G1/G2 |
| PDF report pack | **Executed** — generated by matplotlib, 9 pages, pages inspected |
| Demo video | **Executed** — encoded H.264, decoded and validated with ffmpeg |
| Jupyter notebook | **Executed** — real kernel, outputs embedded, parity assertion passed |
| Oracle DDL, loaders, queries, views, PL/SQL | **Executed and audited** in Oracle AI Database 26ai Free / `FREEPDB1`; core row counts, 7 views, valid package/body, zero invalid objects/errors, and 56 summary rows verified (see `reports/oracle_execution_audit.md`) |
| Power BI project (PBIP) | **Generated and structurally validated** — PBIR validator 0 errors; embedded data round-trips cell-for-cell |
| `.pbix` file | **Included and opened in Power BI Desktop** — project owner confirmed all four report pages working on 8 Dec 2026 |
| Dashboard in a real browser | **Headlessly verified** (jsdom); not separately visually reviewed in a browser. The native Power BI report was opened in Desktop and all four pages were confirmed working by the project owner |
| Push to GitHub | **Not done** — no remote or credentials. A portable bundle is in `dist/` and the commands are below |

---

## Publishing

```bash
# from the bundle, into a fresh folder
git clone dist/apex-media-engagement.bundle apex-media-engagement
cd apex-media-engagement
git remote set-url origin <your-repo-url>
git push -u origin main
```

The ZIP includes the Git working history and a portable bundle snapshot. Because
this final package adds the PBIX and the Oracle execution audit after that snapshot,
commit the updated working tree first, then refresh the bundle with
`git bundle create dist/apex-media-engagement.bundle --all`. Nothing in the
repository is secret; `.venv/`, `.tmp/` and `__pycache__/` are ignored, and the
dataset is synthetic with no personal data.

---

## Assumptions and next steps

Assumptions are listed in `docs/01` §6. The two that most affect the numbers:

1. **Views are the audience base** — impressions are not the denominator.
2. **Missing counters mean zero** — flagged per post so the assumption is auditable.

Natural next steps, not built because they were not requested: a scheduled
experiment to test the Sunday/21:00 window causally, comment-text sentiment to
explain *why* memes win, and a follower-growth cohort model (the export only has
per-post follower snapshots).

# Verification Report — Social Media Engagement Analysis

**Harness:** `scripts/verify_kpis.py` (independent re-derivation, not a unit test of the pipeline)
**Result:** 22/22 checks passed
**Fact table:** 4,185 posts · **Rejected:** 72 rows · **Raw export:** 4,269 rows

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | A1 ER formula matches on 10 sampled posts | **PASS** | max |recomputed - stored| = 0.00000000 pp across 10 posts |
| 2 | A2 zero-view posts carry NULL ER, not 0% | **PASS** | 25 zero-reach posts, all ER null = True |
| 3 | B1 best posting day agrees with pipeline | **PASS** | harness=Sun (10.278%) vs pipeline=Sun |
| 4 | B2 best posting hour agrees with pipeline | **PASS** | harness=21:00 (9.953%) vs pipeline=21:00 |
| 5 | B3 best day beats worst day by a meaningful margin | **PASS** | spread = 1.78 pp (Sun 10.28% vs Mon 8.50%) |
| 6 | C1 top-3 content types agree with pipeline | **PASS** | harness=['Meme & Reaction', 'Fan Poll', 'Match Highlight'] vs pipeline=['Meme & Reaction', 'Fan Poll', 'Match Highlight'] |
| 7 | C2 every named content type ranked | **PASS** | 7 ranked of 7 named types ('Unspecified' excluded by design) |
| 8 | D1 raw = deduped + duplicate rows | **PASS** | raw 4269 - dups 12 = 4257 |
| 9 | D2 deduped = fact + rejected | **PASS** | 4257 = 4185 + 72 |
| 10 | D3 fact has no duplicate post_id | **PASS** | 4185 distinct of 4185 rows |
| 11 | D4 every rejected row has a reason | **PASS** | 6 distinct reasons over 72 rows |
| 12 | E1 zero-view posts present in raw and handled | **PASS** | raw zero-view rows=25, kept+flagged=25 |
| 13 | E2 deleted/removed posts quarantined, not analysed | **PASS** | raw deleted/removed=26, quarantined=26, in fact=0 |
| 14 | E3 viral outliers flagged (not dropped) | **PASS** | 10 flagged of 4185 (0.24%) |
| 15 | F1 every stored ER is within 0..100 | **PASS** | n=4160, min=0.3695, max=25.3016 |
| 16 | F2 no rate without a denominator | **PASS** | 0 rows with views=0 but a non-null ER |
| 17 | F3 no post has engagement above its views | **PASS** | 0 violating rows |
| 18 | F4 no negative counters in the fact table | **PASS** | 0 rows with a negative counter |
| 19 | F5 all foreign keys resolve | **PASS** | no null dimension keys in the fact table |
| 20 | F6 DIM_DATE is one row per calendar date | **PASS** | 699 date rows, unique keys=True, orphan fact dates=0 |
| 21 | G1 SQL platform ER matches pipeline ER | **PASS** | max delta 0.000038 pp across 4 platforms |
| 22 | G2 pooled ER reproduces the headline KPI | **PASS** | 10.1262% vs headline 10.1262% |

## How to reproduce

```bash
.venv/bin/python scripts/generate_raw_data.py   # seeded, deterministic
.venv/bin/python scripts/clean_data.py
.venv/bin/python scripts/verify_kpis.py         # exits non-zero on any FAIL
```

## Scope note

Checks A–F validate the Python pipeline and the published fact table. Check G
re-runs the analytical arithmetic in SQLite to confirm the SQL logic matches.
The Oracle scripts in `sql/` (DDL, SQL*Loader, analytical queries, PL/SQL) were
written and reviewed but require an Oracle instance; they are not executed by
this harness. See the README section "What was and was not executed".

# Oracle execution audit

**Verification date:** 8 December 2026  
**Database:** Oracle AI Database 26ai Free  
**PDB / service:** `FREEPDB1`  
**Schema used:** `SYSTEM`

This record captures the final SQL Developer audit output for the Social Media
Engagement Analysis project. It is an execution record, not a claim that the
synthetic source data came from live social platforms.

## Project table counts

| Table | Rows |
|---|---:|
| `STG_POSTS_RAW` | 4,269 |
| `DIM_DATE` | 699 |
| `DIM_TIME` | 13 |
| `DIM_PLATFORM` | 5 |
| `DIM_CONTENT_TYPE` | 8 |
| `DIM_CAMPAIGN` | 5 |
| `FACT_POST_ENGAGEMENT` | 4,185 |
| `REJECTED_POST_ETL` | 72 |
| `POST_ENGAGEMENT_SUMMARY` | 56 |

## View counts

| View | Rows |
|---|---:|
| `VW_PLATFORM_SCORECARD` | 5 |
| `VW_CONTENT_SCORECARD` | 8 |
| `VW_CAMPAIGN_SCORECARD` | 5 |
| `VW_DATA_QUALITY_SUMMARY` | 6 |
| `VW_MONTHLY_TREND` | 23 |
| `VW_POST_PERFORMANCE` | 4,185 |
| `VW_SCHEDULE_HEATMAP` | 91 |

## Summary table grain breakdown

The `PKG_ENGAGEMENT.P_REFRESH_SUMMARY` procedure completed successfully and
populated `POST_ENGAGEMENT_SUMMARY` with 56 rows.

| Grain | Rows |
|---|---:|
| `PLATFORM` | 5 |
| `CONTENT` | 8 |
| `DOW` | 7 |
| `HOUR` | 13 |
| `MONTH` | 23 |
| **Total** | **56** |

The procedure printed `Last insert rows: 23`; the final `COUNT(*)` and grouped
query confirmed 56 rows in total. The 23 is the final insert batch count, not
the grand total.

## Object health

- `PKG_ENGAGEMENT`: `VALID`
- `PKG_ENGAGEMENT` package body: `VALID`
- Invalid-object query: no rows returned
- Compilation-error query: no rows returned

## Re-run the audit

Run [`../sql/06_final_audit.sql`](../sql/06_final_audit.sql) in SQL Developer
while connected to the project schema in `FREEPDB1`. The script is read-only;
it does not refresh or modify the summary table.

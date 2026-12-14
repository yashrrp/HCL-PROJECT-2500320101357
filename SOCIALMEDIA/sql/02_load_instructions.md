# 02 — Loading the star schema into Oracle

Four SQL*Loader control files, run in a fixed order. Everything they reference is
already in this repository; nothing has to be exported by hand.

| Order | Control file | Loads | Source rows |
|---|---|---|---|
| 1 | `02a_load_staging.ctl` | `STG_POSTS_RAW` (everything `VARCHAR2`, raw as received) | 4,269 |
| 2 | `02b_load_dimensions.ctl` | `DIM_DATE`, `DIM_TIME`, `DIM_PLATFORM`, `DIM_CONTENT_TYPE`, `DIM_CAMPAIGN` | 699 / 13 / 5 / 8 / 5 |
| 3 | `02c_load_fact.ctl` | `FACT_POST_ENGAGEMENT` | 4,185 |
| 4 | `02d_load_rejected.ctl` | `REJECTED_POST_ETL` | 72 |

The dimensions **must** load before the fact: the fact carries five foreign keys
and SQL*Loader will fail every row with `ORA-02291` if a parent key is missing.

## 1. Create the schema and (optionally) a data directory

```sql
-- as SYSDBA, if you want server-side INFILE paths
CREATE OR REPLACE DIRECTORY apex_media_data AS '/opt/apex/media/data';
GRANT READ, WRITE ON DIRECTORY apex_media_data TO media_analyst;
```

Reading the local path in the control files (`INFILE 'data/...'`) works when you
run `sqlldr` on the same machine as the files. On a remote database, change every
`INFILE` to `INFILE 'apex_media_data:posts_raw.csv'` style and copy the CSVs to
that directory.

## 2. Run the loads

```bash
sqlplus media_analyst/pass@//dbhost:1521/ORCLPDB1 @sql/01_schema.sql

sqlldr userid=media_analyst/pass@//dbhost:1521/ORCLPDB1 \
       control=sql/02a_load_staging.ctl \
       log=logs/sqlldr_staging.log bad=logs/sqlldr_staging.bad

sqlldr userid=media_analyst/pass@//dbhost:1521/ORCLPDB1 \
       control=sql/02b_load_dimensions.ctl \
       log=logs/sqlldr_dims.log bad=logs/sqlldr_dims.bad

sqlldr userid=media_analyst/pass@//dbhost:1521/ORCLPDB1 \
       control=sql/02c_load_fact.ctl \
       log=logs/sqlldr_fact.log bad=logs/sqlldr_fact.bad

sqlldr userid=media_analyst/pass@//dbhost:1521/ORCLPDB1 \
       control=sql/02d_load_rejected.ctl \
       log=logs/sqlldr_rejected.log bad=logs/sqlldr_rejected.bad
```

`mkdir -p logs` first. Every control file refuses to hide problems: `ERRORS` is
capped low, and the `.bad` file holds any row the loader could not commit.

## 3. Build the PL/SQL objects after the fact is loaded

```bash
sqlplus media_analyst/pass@//dbhost:1521/ORCLPDB1 @sql/04_views.sql
sqlplus media_analyst/pass@//dbhost:1521/ORCLPDB1 @sql/05_plsql.sql
```

`05_plsql.sql` compiles the package, then schedules `JOB_ENGAGEMENT_REFRESH` at
02:15 daily. Run it after the load, not before: `p_refresh_summary` reads the fact.

## 4. Validate the load

This query is the gate. It must return `OK` for all three checks:

```sql
WITH c AS (
  SELECT (SELECT COUNT(*) FROM stg_posts_raw)                 AS staged,
         (SELECT COUNT(*) FROM fact_post_engagement)          AS fact,
         (SELECT COUNT(*) FROM rejected_post_etl)             AS rejected,
         (SELECT COUNT(DISTINCT post_id) FROM stg_posts_raw)  AS distinct_ids
  FROM dual
)
SELECT staged, distinct_ids, staged - distinct_ids AS duplicates,
       fact, rejected, fact + rejected AS fact_plus_rejected,
       CASE WHEN staged - distinct_ids = 12
             AND fact = 4185 AND rejected = 72
             AND fact + rejected = distinct_ids THEN 'OK' ELSE 'CHECK FAILED' END AS status
FROM   c;
```

Then run the analysis and views:

```bash
sqlplus media_analyst/pass@//dbhost:1521/ORCLPDB1 @sql/03_analysis_queries.sql
```

Q15 of that file is the same reconciliation, written for a reviewer who only has
SQL access.

## 5. Expected smoke-test values

These come from the Python pipeline and are what the Oracle tables should return
(they are asserted by `scripts/verify_kpis.py`):

| Metric | Expected |
|---|---|
| Fact rows | 4,185 |
| Rejected rows | 72 |
| Zero-reach posts | 25 |
| Viral posts | 10 |
| Pooled ER (all reach) | 10.1262% |
| Pooled ER (organic) | 9.4448% |
| Best weekday | Sunday |
| Best hour | 21:00 |

If Oracle disagrees by more than 0.01 pp, the load — not the analysis — is wrong:
check `.bad` files and the character set (`CHARACTERSET UTF8` in every control file).

## 6. Common failures

| Symptom | Cause | Fix |
|---|---|---|
| `ORA-02291: integrity constraint violated` on the fact load | dimensions loaded after the fact, or a dimension CSV edited | reload dimensions first |
| `ORA-00001: unique constraint violated` on `uq_fact_post_id` | fact loaded twice with `APPEND` | `TRUNCATE TABLE fact_post_engagement;` and reload |
| `ORA-01438: value larger than specified precision` | a counter exceeds `NUMBER(12)` | inspect the row; this dataset's maximum is 13.5M views |
| `ORA-01861: literal does not match format string` on `DIM_DATE` | `NLS_DATE_FORMAT` differs and the `DATE "YYYY-MM-DD"` mask was removed | keep the mask in `02b_load_dimensions.ctl` |
| Garbled titles (`Ã©`) | client NLS / file encoded as UTF-8 but loader reading a different set | keep `CHARACTERSET UTF8`; do not convert the CSVs to ANSI |
| Loaded 0 rows | `INFILE` path relative to the wrong working directory | run `sqlldr` from the repository root, as shown above |

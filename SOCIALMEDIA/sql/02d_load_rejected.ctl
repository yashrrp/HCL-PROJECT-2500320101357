-- =============================================================================
--  02d_load_rejected.ctl : SQL*Loader control file for the quarantine register
--
--  clean_data.py writes data/processed/star/rejected_post_etl.csv with exactly
--  these seven columns, in this order, carrying the *original* source strings
--  (the '31/02/2026', the '-40') so the audit row shows what was wrong.
-- =============================================================================

OPTIONS (SKIP=1, ERRORS=1000, DIRECT=FALSE)
LOAD DATA
CHARACTERSET UTF8
INFILE 'data/processed/star/rejected_post_etl.csv'
APPEND
INTO TABLE rejected_post_etl
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  post_id,
  published_at_raw,
  platform_raw,
  content_type_raw,
  views_raw,
  likes_raw,
  quarantine_reason
)

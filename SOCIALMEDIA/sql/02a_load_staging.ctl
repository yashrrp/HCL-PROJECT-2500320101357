-- =============================================================================
--  02a_load_staging.ctl : SQL*Loader control file for the RAW export
--
--  Loads data/raw/posts_raw.csv into stg_posts_raw exactly as received.
--  Every column is VARCHAR2, so no row can be lost to a type mismatch: the
--  bad values ('12.4k', '31/02/2026', empty views) are the *point* of staging
--  and are cleaned downstream where they can be counted and reported.
--
--  Run from the project root:
--    sqlldr userid=user/pass@//host:1521/service \
--           control=sql/02a_load_staging.ctl \
--           log=logs/sqlldr_staging.log \
--           bad=logs/sqlldr_staging.bad
-- =============================================================================

OPTIONS (SKIP=1, ERRORS=100000, DIRECT=FALSE)
LOAD DATA
CHARACTERSET UTF8
INFILE 'data/raw/posts_raw.csv'
APPEND
INTO TABLE stg_posts_raw
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  post_id,
  published_at,
  platform,
  content_type,
  title,
  campaign,
  duration_sec,
  views,
  impressions,
  likes,
  comments,
  shares,
  saves,
  link_clicks,
  new_followers,
  status,
  followers_at_post
)

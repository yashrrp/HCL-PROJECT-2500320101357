-- =============================================================================
--  02c_load_fact.ctl : SQL*Loader control file for the fact table
--
--  FACT_POST_ENGAGEMENT has 29 columns; the CSV has exactly the same 29 in the
--  same order (scripts/clean_data.py writes fact_cols in DDL order). The title
--  is the only free-text column, hence OPTIONALLY ENCLOSED BY '"'.
--
--  Run after the dimensions, from the project root:
--    sqlldr userid=... control=sql/02c_load_fact.ctl \
--           log=logs/sqlldr_fact.log bad=logs/sqlldr_fact.bad
-- =============================================================================

OPTIONS (SKIP=1, ERRORS=100, DIRECT=FALSE)
LOAD DATA
CHARACTERSET UTF8
INFILE 'data/processed/star/fact_post_engagement.csv'
APPEND
INTO TABLE fact_post_engagement
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  post_sk,
  post_id,
  date_key,
  time_key,
  platform_key,
  content_key,
  campaign_key,
  title                  CHAR(400),
  duration_sec,
  views,
  impressions,
  likes,
  comments,
  shares,
  saves,
  link_clicks,
  new_followers,
  followers_at_post,
  total_engagements,
  engagement_rate_pct,
  amplification_rate_pct,
  save_rate_pct,
  view_rate_pct,
  follower_conversion_pct,
  efficiency_index,
  is_viral,
  zero_reach,
  imputed_engagement
)

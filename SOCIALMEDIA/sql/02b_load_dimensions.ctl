-- =============================================================================
--  02b_load_dimensions.ctl : SQL*Loader control file for the dimension files
--
--  Dimensions are already canonical when Python writes them, so they can be
--  typed directly. Numbers and dates are converted by the loader.
--
--  Run from the project root (order matters for the fact load, not for these):
--    sqlldr userid=... control=sql/02b_load_dimensions.ctl \
--           log=logs/sqlldr_dims.log
-- =============================================================================

OPTIONS (SKIP=1, ERRORS=1000, DIRECT=FALSE)
LOAD DATA
CHARACTERSET UTF8

-- ---------------------------------------------------------------------------
INFILE 'data/processed/star/dim_date.csv'
APPEND
INTO TABLE dim_date
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  date_key,
  full_date     DATE "YYYY-MM-DD",
  year,
  quarter,
  quarter_label,
  month,
  month_name,
  month_abbr,
  year_month,
  day_of_month,
  iso_week,
  day_of_week,
  day_name,
  day_abbr,
  is_weekend
)

-- ---------------------------------------------------------------------------
INFILE 'data/processed/star/dim_time.csv'
APPEND
INTO TABLE dim_time
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  time_key,
  hour_of_day,
  hour_label,
  day_part
)

-- ---------------------------------------------------------------------------
INFILE 'data/processed/star/dim_platform.csv'
APPEND
INTO TABLE dim_platform
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  platform_key,
  platform_name
)

-- ---------------------------------------------------------------------------
INFILE 'data/processed/star/dim_content_type.csv'
APPEND
INTO TABLE dim_content_type
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  content_key,
  content_type,
  content_group
)

-- ---------------------------------------------------------------------------
INFILE 'data/processed/star/dim_campaign.csv'
APPEND
INTO TABLE dim_campaign
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  campaign_key,
  campaign_name
)

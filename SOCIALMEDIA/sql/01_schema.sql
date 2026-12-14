-- =============================================================================
--  Social Media Engagement Analysis - Apex Arena Media
--  01_schema.sql : star schema DDL (Oracle 19c+)
--
--  Grain of FACT_POST_ENGAGEMENT : one row per published post.
--  Load order: DIM_* -> FACT_POST_ENGAGEMENT -> REJECTED_POST_ETL
--
--  Run as the project schema owner:
--    sqlplus user/pass@//host:1521/service @sql/01_schema.sql
-- =============================================================================

SET DEFINE OFF
SET SERVEROUTPUT ON

-- -----------------------------------------------------------------------------
-- 0. Clean slate (safe re-run). Drop children before parents.
-- -----------------------------------------------------------------------------
BEGIN
  FOR t IN (SELECT table_name FROM user_tables
            WHERE table_name IN ('FACT_POST_ENGAGEMENT','REJECTED_POST_ETL',
                                 'POST_ENGAGEMENT_SUMMARY','STG_POSTS_RAW',
                                 'DIM_DATE','DIM_TIME','DIM_PLATFORM',
                                 'DIM_CONTENT_TYPE','DIM_CAMPAIGN'))
  LOOP
    EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
  END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. Staging: the raw API export, every column VARCHAR2 on purpose.
--    Nothing is typed here, so the load can never fail on a '12.4k' or a
--    '31/02/2026 19:00'. Typing happens in Python (scripts/clean_data.py).
-- -----------------------------------------------------------------------------
CREATE TABLE stg_posts_raw (
  post_id             VARCHAR2(40),
  published_at        VARCHAR2(40),
  platform            VARCHAR2(40),
  content_type        VARCHAR2(60),
  title               VARCHAR2(400),
  campaign            VARCHAR2(60),
  duration_sec        VARCHAR2(20),
  views               VARCHAR2(20),
  impressions         VARCHAR2(20),
  likes               VARCHAR2(20),
  comments            VARCHAR2(20),
  shares              VARCHAR2(20),
  saves               VARCHAR2(20),
  link_clicks         VARCHAR2(20),
  new_followers       VARCHAR2(20),
  status              VARCHAR2(20),
  followers_at_post   VARCHAR2(20)
);

-- -----------------------------------------------------------------------------
-- 2. Dimensions
-- -----------------------------------------------------------------------------
CREATE TABLE dim_date (
  date_key        NUMBER(8)     NOT NULL,
  full_date       DATE          NOT NULL,
  year            NUMBER(4)     NOT NULL,
  quarter         NUMBER(1)     NOT NULL,
  quarter_label   VARCHAR2(2)   NOT NULL,
  month           NUMBER(2)     NOT NULL,
  month_name      VARCHAR2(12)  NOT NULL,
  month_abbr      VARCHAR2(3)   NOT NULL,
  year_month      CHAR(7)       NOT NULL,
  day_of_month    NUMBER(2)     NOT NULL,
  iso_week        NUMBER(2)     NOT NULL,
  day_of_week     NUMBER(1)     NOT NULL,   -- 1 = Monday .. 7 = Sunday
  day_name        VARCHAR2(9)   NOT NULL,
  day_abbr        VARCHAR2(3)   NOT NULL,
  is_weekend      NUMBER(1)     DEFAULT 0 NOT NULL,
  CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
  CONSTRAINT ck_dim_date_dow CHECK (day_of_week BETWEEN 1 AND 7),
  CONSTRAINT ck_dim_date_weekend CHECK (is_weekend IN (0,1))
);

CREATE TABLE dim_time (
  time_key        NUMBER(2)     NOT NULL,   -- hour of day 0..23
  hour_of_day     NUMBER(2)     NOT NULL,
  hour_label      VARCHAR2(8)   NOT NULL,
  day_part        VARCHAR2(12)  NOT NULL,
  CONSTRAINT pk_dim_time PRIMARY KEY (time_key),
  CONSTRAINT ck_dim_time_hour CHECK (hour_of_day BETWEEN 0 AND 23)
);

CREATE TABLE dim_platform (
  platform_key    NUMBER(3)     NOT NULL,
  platform_name   VARCHAR2(30)  NOT NULL,
  CONSTRAINT pk_dim_platform PRIMARY KEY (platform_key),
  CONSTRAINT uq_dim_platform UNIQUE (platform_name)
);

CREATE TABLE dim_content_type (
  content_key     NUMBER(3)     NOT NULL,
  content_type    VARCHAR2(40)  NOT NULL,
  content_group   VARCHAR2(20)  NOT NULL,
  CONSTRAINT pk_dim_content_type PRIMARY KEY (content_key),
  CONSTRAINT uq_dim_content_type UNIQUE (content_type)
);

CREATE TABLE dim_campaign (
  campaign_key    NUMBER(3)     NOT NULL,
  campaign_name   VARCHAR2(40)  NOT NULL,
  CONSTRAINT pk_dim_campaign PRIMARY KEY (campaign_key),
  CONSTRAINT uq_dim_campaign UNIQUE (campaign_name)
);

-- -----------------------------------------------------------------------------
-- 3. Fact
-- -----------------------------------------------------------------------------
CREATE TABLE fact_post_engagement (
  post_sk                  NUMBER(10)    NOT NULL,
  post_id                  VARCHAR2(40)  NOT NULL,
  date_key                 NUMBER(8)     NOT NULL,
  time_key                 NUMBER(2)     NOT NULL,
  platform_key             NUMBER(3)     NOT NULL,
  content_key              NUMBER(3)     NOT NULL,
  campaign_key             NUMBER(3)     NOT NULL,
  title                    VARCHAR2(400),
  duration_sec             NUMBER(6)     DEFAULT 0 NOT NULL,
  views                    NUMBER(12)    DEFAULT 0 NOT NULL,
  impressions              NUMBER(12)    DEFAULT 0 NOT NULL,
  likes                    NUMBER(12)    DEFAULT 0 NOT NULL,
  comments                 NUMBER(12)    DEFAULT 0 NOT NULL,
  shares                   NUMBER(12)    DEFAULT 0 NOT NULL,
  saves                    NUMBER(12)    DEFAULT 0 NOT NULL,
  link_clicks              NUMBER(12)    DEFAULT 0 NOT NULL,
  new_followers            NUMBER(12)    DEFAULT 0 NOT NULL,
  followers_at_post        NUMBER(12),
  total_engagements        NUMBER(12)    DEFAULT 0 NOT NULL,
  engagement_rate_pct      NUMBER(9,4),          -- NULL when views = 0
  amplification_rate_pct   NUMBER(9,4),
  save_rate_pct            NUMBER(9,4),
  view_rate_pct            NUMBER(9,4),
  follower_conversion_pct  NUMBER(9,4),
  efficiency_index         NUMBER(9,2),
  is_viral                 NUMBER(1)     DEFAULT 0 NOT NULL,
  zero_reach               NUMBER(1)     DEFAULT 0 NOT NULL,
  imputed_engagement       NUMBER(1)     DEFAULT 0 NOT NULL,
  CONSTRAINT pk_fact_post PRIMARY KEY (post_sk),
  CONSTRAINT uq_fact_post_id UNIQUE (post_id),
  CONSTRAINT fk_fact_date     FOREIGN KEY (date_key)     REFERENCES dim_date (date_key),
  CONSTRAINT fk_fact_time     FOREIGN KEY (time_key)     REFERENCES dim_time (time_key),
  CONSTRAINT fk_fact_platform FOREIGN KEY (platform_key) REFERENCES dim_platform (platform_key),
  CONSTRAINT fk_fact_content  FOREIGN KEY (content_key)  REFERENCES dim_content_type (content_key),
  CONSTRAINT fk_fact_campaign FOREIGN KEY (campaign_key) REFERENCES dim_campaign (campaign_key),
  -- The two invariants the cleaning step guarantees, enforced by the database:
  CONSTRAINT ck_fact_eng_nonneg CHECK (likes >= 0 AND comments >= 0 AND shares >= 0 AND saves >= 0),
  CONSTRAINT ck_fact_views_nonneg CHECK (views >= 0 AND impressions >= 0),
  CONSTRAINT ck_fact_er_band CHECK (engagement_rate_pct IS NULL
                                    OR engagement_rate_pct BETWEEN 0 AND 100),
  CONSTRAINT ck_fact_flags CHECK (is_viral IN (0,1) AND zero_reach IN (0,1)
                                  AND imputed_engagement IN (0,1)),
  -- No rate may exist without a denominator.
  CONSTRAINT ck_fact_er_requires_views CHECK (views > 0 OR engagement_rate_pct IS NULL)
);

CREATE INDEX ix_fact_date     ON fact_post_engagement (date_key);
CREATE INDEX ix_fact_platform ON fact_post_engagement (platform_key, content_key);
CREATE INDEX ix_fact_time     ON fact_post_engagement (time_key);
CREATE INDEX ix_fact_flags    ON fact_post_engagement (is_viral, zero_reach);

-- -----------------------------------------------------------------------------
-- 4. Quarantine register: every rejected row, with its reason, for audit.
-- -----------------------------------------------------------------------------
CREATE TABLE rejected_post_etl (
  post_id             VARCHAR2(40),
  published_at_raw    VARCHAR2(40),
  platform_raw        VARCHAR2(40),
  content_type_raw    VARCHAR2(60),
  views_raw           VARCHAR2(20),
  likes_raw           VARCHAR2(20),
  quarantine_reason   VARCHAR2(40) NOT NULL,
  quarantined_on      DATE DEFAULT SYSDATE NOT NULL
);

CREATE INDEX ix_rejected_reason ON rejected_post_etl (quarantine_reason);

-- -----------------------------------------------------------------------------
-- 5. Summary table refreshed by PL/SQL (pkg_engagement.p_refresh_summary).
-- -----------------------------------------------------------------------------
CREATE TABLE post_engagement_summary (
  summary_key        NUMBER(10) GENERATED ALWAYS AS IDENTITY,
  grain              VARCHAR2(20) NOT NULL,   -- PLATFORM | CONTENT | DOW | HOUR | MONTH
  grain_value        VARCHAR2(40) NOT NULL,
  posts              NUMBER(8)    NOT NULL,
  views              NUMBER(14)   NOT NULL,
  engagements        NUMBER(14)   NOT NULL,
  pooled_er_pct      NUMBER(9,4),
  median_er_pct      NUMBER(9,4),
  refreshed_at       DATE DEFAULT SYSDATE NOT NULL,
  CONSTRAINT pk_post_engagement_summary PRIMARY KEY (summary_key)
);

COMMENT ON TABLE  fact_post_engagement IS 'Grain: one row per published social post. Zero-reach posts are kept and flagged, never deleted.';
COMMENT ON COLUMN fact_post_engagement.engagement_rate_pct IS '(likes+comments+shares+saves)/views*100. NULL when views = 0 by design.';
COMMENT ON COLUMN fact_post_engagement.is_viral IS 'Robust z-score of log10(views) >= 3.5 (median/MAD), see pkg_engagement.p_flag_viral.';
COMMENT ON COLUMN fact_post_engagement.efficiency_index IS 'Post ER / platform median ER * 100. 100 = typical for that platform.';

PROMPT Schema created: 9 tables, 5 dimensions, 1 fact, 1 quarantine register.

-- =============================================================================
--  Social Media Engagement Analysis - Apex Arena Media
--  05_plsql.sql : engagement-rate function, robust viral flagger, summary refresh
--
--  The engagement-rate formula lives in exactly one place (f_engagement_rate).
--  Both the viral flagger and the summary refresh call it, so a change to the
--  KPI definition propagates instead of drifting between queries and dashboard.
-- =============================================================================

SET DEFINE OFF
SET SERVEROUTPUT ON

CREATE OR REPLACE PACKAGE pkg_engagement AS
  -- Guarded engagement rate: NULL, never 0 and never a divide-by-zero, when the
  -- denominator is missing or zero.
  FUNCTION f_engagement_rate (p_views    IN NUMBER,
                              p_engagements IN NUMBER) RETURN NUMBER
    DETERMINISTIC;

  FUNCTION f_efficiency_index (p_er      IN NUMBER,
                               p_median  IN NUMBER) RETURN NUMBER
    DETERMINISTIC;

  -- Recompute is_viral from a robust z-score of log10(views), per platform.
  PROCEDURE p_flag_viral (p_threshold IN NUMBER DEFAULT 3.5,
                          p_flagged   OUT NUMBER);

  -- Rebuild the aggregate summary table from the fact table.
  PROCEDURE p_refresh_summary (p_rows OUT NUMBER);

  -- Single call used by the nightly job.
  PROCEDURE p_nightly_maintenance;
END pkg_engagement;
/

CREATE OR REPLACE PACKAGE BODY pkg_engagement AS

  FUNCTION f_engagement_rate (p_views IN NUMBER, p_engagements IN NUMBER)
  RETURN NUMBER IS
  BEGIN
    IF p_views IS NULL OR p_views <= 0 THEN
      RETURN NULL;                       -- rate is undefined without a base
    END IF;
    IF p_engagements IS NULL OR p_engagements < 0 THEN
      RETURN NULL;                       -- refuse to publish a corrupt rate
    END IF;
    -- Cap at 100%: engagement cannot exceed the audience that saw the post.
    RETURN LEAST(ROUND(p_engagements / p_views * 100, 4), 100);
  END f_engagement_rate;

  FUNCTION f_efficiency_index (p_er IN NUMBER, p_median IN NUMBER)
  RETURN NUMBER IS
  BEGIN
    IF p_er IS NULL OR p_median IS NULL OR p_median = 0 THEN
      RETURN NULL;
    END IF;
    RETURN ROUND(p_er / p_median * 100, 2);   -- 100 = typical for its platform
  END f_efficiency_index;

  PROCEDURE p_flag_viral (p_threshold IN NUMBER DEFAULT 3.5,
                          p_flagged   OUT NUMBER) IS
    l_median NUMBER;
    l_mad    NUMBER;
    l_scale  NUMBER;
  BEGIN
    -- Median of log10(views) across the whole reachable population.
    SELECT MEDIAN(LOG(10, views)) INTO l_median
    FROM   fact_post_engagement
    WHERE  views > 0;

    -- Median absolute deviation, computed as its own aggregate because Oracle
    -- will not allow a nested analytic inside MEDIAN.
    SELECT MEDIAN(ABS(LOG(10, views) - l_median)) INTO l_mad
    FROM   fact_post_engagement
    WHERE  views > 0;

    l_scale := CASE WHEN NVL(l_mad, 0) = 0 THEN 1 ELSE 1.4826 * l_mad END;

    UPDATE fact_post_engagement
    SET    is_viral = CASE
             WHEN views > 0
              AND (LOG(10, views) - l_median) / l_scale >= p_threshold THEN 1
             ELSE 0
           END;

    p_flagged := SQL%ROWCOUNT;
    COMMIT;
  END p_flag_viral;

  PROCEDURE p_refresh_summary (p_rows OUT NUMBER) IS
  BEGIN
    DELETE FROM post_engagement_summary;

    -- By platform
    INSERT INTO post_engagement_summary
      (grain, grain_value, posts, views, engagements, pooled_er_pct, median_er_pct)
    SELECT 'PLATFORM', p.platform_name, COUNT(*), SUM(f.views),
           SUM(f.total_engagements),
           f_engagement_rate(SUM(f.views), SUM(f.total_engagements)),
           MEDIAN(f.engagement_rate_pct)
    FROM   fact_post_engagement f
    JOIN   dim_platform p ON p.platform_key = f.platform_key
    WHERE  f.views > 0
    GROUP  BY p.platform_name;

    -- By content type (organic only: viral outliers are not a content strategy)
    INSERT INTO post_engagement_summary
      (grain, grain_value, posts, views, engagements, pooled_er_pct, median_er_pct)
    SELECT 'CONTENT', c.content_type, COUNT(*), SUM(f.views),
           SUM(f.total_engagements),
           f_engagement_rate(SUM(f.views), SUM(f.total_engagements)),
           MEDIAN(f.engagement_rate_pct)
    FROM   fact_post_engagement f
    JOIN   dim_content_type c ON c.content_key = f.content_key
    WHERE  f.views > 0 AND f.is_viral = 0
    GROUP  BY c.content_type;

    -- By weekday
    INSERT INTO post_engagement_summary
      (grain, grain_value, posts, views, engagements, pooled_er_pct, median_er_pct)
    SELECT 'DOW', d.day_name, COUNT(*), SUM(f.views), SUM(f.total_engagements),
           f_engagement_rate(SUM(f.views), SUM(f.total_engagements)),
           MEDIAN(f.engagement_rate_pct)
    FROM   fact_post_engagement f
    JOIN   dim_date d ON d.date_key = f.date_key
    WHERE  f.views > 0 AND f.is_viral = 0
    GROUP  BY d.day_name, d.day_of_week;

    -- By hour of day
    INSERT INTO post_engagement_summary
      (grain, grain_value, posts, views, engagements, pooled_er_pct, median_er_pct)
    SELECT 'HOUR', t.hour_label, COUNT(*), SUM(f.views), SUM(f.total_engagements),
           f_engagement_rate(SUM(f.views), SUM(f.total_engagements)),
           MEDIAN(f.engagement_rate_pct)
    FROM   fact_post_engagement f
    JOIN   dim_time t ON t.time_key = f.time_key
    WHERE  f.views > 0 AND f.is_viral = 0
    GROUP  BY t.hour_label, t.hour_of_day;

    -- By month
    INSERT INTO post_engagement_summary
      (grain, grain_value, posts, views, engagements, pooled_er_pct, median_er_pct)
    SELECT 'MONTH', d.year_month, COUNT(*), SUM(f.views), SUM(f.total_engagements),
           f_engagement_rate(SUM(f.views), SUM(f.total_engagements)),
           MEDIAN(f.engagement_rate_pct)
    FROM   fact_post_engagement f
    JOIN   dim_date d ON d.date_key = f.date_key
    WHERE  f.views > 0 AND f.is_viral = 0
    GROUP  BY d.year_month;

    p_rows := SQL%ROWCOUNT;
    COMMIT;
  END p_refresh_summary;

  -- NB: local helpers must be declared before use in a package body, so the
  -- summary refresh calls the package-level f_engagement_rate directly.

  PROCEDURE p_nightly_maintenance IS
    l_viral NUMBER;
    l_rows  NUMBER;
  BEGIN
    p_flag_viral(3.5, l_viral);
    p_refresh_summary(l_rows);
    DBMS_OUTPUT.PUT_LINE('viral flagged: ' || l_viral || ' | summary rows: ' || l_rows);
  END p_nightly_maintenance;

END pkg_engagement;
/

-- -----------------------------------------------------------------------------
-- Nightly refresh at 02:15, no overlap with the social export window.
-- -----------------------------------------------------------------------------
BEGIN
  DBMS_SCHEDULER.drop_job('JOB_ENGAGEMENT_REFRESH', force => TRUE);
EXCEPTION WHEN OTHERS THEN NULL;
END;
/

BEGIN
  DBMS_SCHEDULER.create_job (
    job_name        => 'JOB_ENGAGEMENT_REFRESH',
    job_type        => 'PLSQL_BLOCK',
    job_action      => 'BEGIN pkg_engagement.p_nightly_maintenance; END;',
    start_date      => TRUNC(SYSDATE) + 1 + 2/24 + 15/1440,
    repeat_interval => 'FREQ=DAILY;BYHOUR=2;BYMINUTE=15',
    enabled         => TRUE,
    comments        => 'Recompute viral flags and refresh the engagement summary.');
END;
/

-- Smoke test after a load:
--   SELECT pkg_engagement.f_engagement_rate(1000, 85) FROM dual;   -- 8.5
--   SELECT pkg_engagement.f_engagement_rate(0, 85)    FROM dual;   -- NULL
--   SELECT pkg_engagement.f_efficiency_index(85, 60)  FROM dual;   -- 141.67

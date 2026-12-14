-- =============================================================================
--  Social Media Engagement Analysis - Apex Arena Media
--  04_views.sql : reporting layer consumed by Power BI / the dashboard export
--
--  One view per question a stakeholder actually asks, so the BI file never
--  contains business logic. Every rate uses NULLIF so a zero-reach post can
--  never raise a division error or silently become 0%.
-- =============================================================================

SET DEFINE OFF

CREATE OR REPLACE VIEW vw_post_performance AS
SELECT f.post_sk,
       f.post_id,
       f.title,
       p.platform_name,
       c.content_type,
       c.content_group,
       k.campaign_name,
       d.full_date,
       d.day_name,
       d.day_abbr,
       d.is_weekend,
       d.year_month,
       d.year,
       d.quarter_label,
       t.hour_of_day,
       t.hour_label,
       t.day_part,
       f.views,
       f.impressions,
       f.likes,
       f.comments,
       f.shares,
       f.saves,
       f.total_engagements,
       f.engagement_rate_pct,
       f.amplification_rate_pct,
       f.save_rate_pct,
       f.view_rate_pct,
       f.follower_conversion_pct,
       f.efficiency_index,
       f.is_viral,
       f.zero_reach,
       CASE WHEN f.views = 0 THEN 'No reach'
            WHEN f.is_viral = 1 THEN 'Viral outlier'
            WHEN f.efficiency_index >= 130 THEN 'Over-performing'
            WHEN f.efficiency_index <= 70 THEN 'Under-performing'
            ELSE 'Typical' END                                        AS performance_band
FROM   fact_post_engagement f
JOIN   dim_platform p       ON p.platform_key = f.platform_key
JOIN   dim_content_type c   ON c.content_key  = f.content_key
JOIN   dim_campaign k       ON k.campaign_key = f.campaign_key
JOIN   dim_date d           ON d.date_key     = f.date_key
JOIN   dim_time t           ON t.time_key     = f.time_key;

CREATE OR REPLACE VIEW vw_platform_scorecard AS
SELECT platform_name,
       COUNT(*)                                                       AS posts,
       SUM(views)                                                     AS views,
       SUM(total_engagements)                                         AS engagements,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views),0) * 100, 3)  AS pooled_er_pct,
       ROUND(MEDIAN(engagement_rate_pct), 3)                          AS median_er_pct,
       ROUND(SUM(shares) / NULLIF(SUM(views),0) * 100, 3)             AS amplification_pct,
       ROUND(SUM(new_followers) / NULLIF(SUM(views),0) * 100, 3)      AS follower_conversion_pct,
       ROUND(SUM(CASE WHEN is_viral = 1 THEN views END)
             / NULLIF(SUM(views),0) * 100, 2)                         AS viral_reach_share_pct,
       SUM(zero_reach)                                                AS zero_reach_posts
FROM   vw_post_performance
WHERE  views > 0
GROUP  BY platform_name;

CREATE OR REPLACE VIEW vw_content_scorecard AS
SELECT content_type,
       content_group,
       COUNT(*)                                                       AS posts,
       SUM(views)                                                     AS views,
       SUM(total_engagements)                                         AS engagements,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views),0) * 100, 3)  AS pooled_er_pct,
       ROUND(MEDIAN(engagement_rate_pct), 3)                          AS median_er_pct,
       RANK() OVER (ORDER BY SUM(total_engagements) / NULLIF(SUM(views),0) DESC)
                                                                      AS er_rank
FROM   vw_post_performance
WHERE  views > 0 AND is_viral = 0
GROUP  BY content_type, content_group;

CREATE OR REPLACE VIEW vw_schedule_heatmap AS
SELECT day_abbr,
       day_name,
       day_of_week,
       hour_of_day,
       hour_label,
       day_part,
       COUNT(*)                                                       AS posts,
       SUM(views)                                                     AS views,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views),0) * 100, 2)  AS pooled_er_pct
FROM   vw_post_performance
WHERE  views > 0 AND is_viral = 0
GROUP  BY day_abbr, day_name, day_of_week, hour_of_day, hour_label, day_part;

CREATE OR REPLACE VIEW vw_campaign_scorecard AS
WITH camp AS (
  SELECT campaign_name,
         COUNT(*)                                                     AS posts,
         SUM(views)                                                   AS views,
         SUM(total_engagements)                                       AS engagements
  FROM   vw_post_performance
  WHERE  views > 0 AND is_viral = 0
  GROUP  BY campaign_name
), baseline AS (
  SELECT engagements / views AS b FROM camp WHERE campaign_name = 'Always-On'
)
SELECT campaign_name,
       posts,
       views,
       ROUND(engagements / views * 100, 3)                            AS pooled_er_pct,
       ROUND((engagements / views) / (SELECT b FROM baseline) * 100 - 100, 1)
                                                                      AS lift_vs_baseline_pct
FROM   camp;

CREATE OR REPLACE VIEW vw_monthly_trend AS
SELECT year_month,
       COUNT(*)                                                       AS posts,
       SUM(views)                                                     AS views,
       SUM(total_engagements)                                         AS engagements,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views),0) * 100, 3)  AS pooled_er_pct,
       ROUND(LAG(SUM(total_engagements) / NULLIF(SUM(views),0))
             OVER (ORDER BY year_month), 3)                           AS prev_month_er_pct
FROM   vw_post_performance
WHERE  views > 0 AND is_viral = 0
GROUP  BY year_month;

CREATE OR REPLACE VIEW vw_data_quality_summary AS
SELECT 'Fact rows (published)' AS metric, TO_CHAR(COUNT(*)) AS value
FROM   fact_post_engagement
UNION ALL
SELECT 'Zero-reach posts', TO_CHAR(SUM(zero_reach)) FROM fact_post_engagement
UNION ALL
SELECT 'Viral outliers', TO_CHAR(SUM(is_viral)) FROM fact_post_engagement
UNION ALL
SELECT 'Posts with imputed counters', TO_CHAR(SUM(imputed_engagement)) FROM fact_post_engagement
UNION ALL
SELECT 'Quarantined rows', TO_CHAR(COUNT(*)) FROM rejected_post_etl
UNION ALL
SELECT 'Staged raw rows', TO_CHAR(COUNT(*)) FROM stg_posts_raw;

PROMPT Views created: vw_post_performance, vw_platform_scorecard, vw_content_scorecard,
PROMPT               vw_schedule_heatmap, vw_campaign_scorecard, vw_monthly_trend,
PROMPT               vw_data_quality_summary

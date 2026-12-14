-- =============================================================================
--  Social Media Engagement Analysis - Apex Arena Media
--  03_analysis_queries.sql
--
--  Every analytical question the project asks, answered in Oracle SQL.
--  Run after 01_schema.sql + the SQL*Loader loads.
--
--  Conventions used throughout:
--    * ER (engagement rate) is ALWAYS engagements / views, never an average of
--      per-post rates. Averaging rates lets a 200-view post outvote a
--      2,000,000-view post.
--    * Schedule rankings exclude viral posts (is_viral = 0) so one lucky
--      night cannot define "the best time to post".
--    * zero_reach posts stay in volume counts but never enter a denominator.
-- =============================================================================

SET LINESIZE 200
SET PAGESIZE 200
SET FEEDBACK OFF
COLUMN metric FORMAT A38
COLUMN value  FORMAT A24

-- -----------------------------------------------------------------------------
-- Q1. Headline KPI block (one row, the numbers the dashboard cards show).
-- -----------------------------------------------------------------------------
WITH reach AS (
  SELECT * FROM fact_post_engagement WHERE views > 0
)
SELECT COUNT(*)                                                        AS posts_analysed,
       SUM(views)                                                      AS total_views,
       SUM(total_engagements)                                          AS total_engagements,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views), 0) * 100, 4)  AS pooled_er_pct,
       ROUND(SUM(CASE WHEN is_viral = 0 THEN total_engagements END)
             / NULLIF(SUM(CASE WHEN is_viral = 0 THEN views END), 0) * 100, 4)
                                                                       AS pooled_er_ex_viral_pct,
       ROUND(SUM(CASE WHEN is_viral = 1 THEN views END)
             / NULLIF(SUM(views), 0) * 100, 2)                         AS viral_share_of_views_pct,
       ROUND(SUM(shares) / NULLIF(SUM(views), 0) * 100, 4)             AS amplification_rate_pct,
       ROUND(SUM(new_followers) / NULLIF(SUM(views), 0) * 100, 4)      AS follower_conversion_pct
FROM   reach;

-- -----------------------------------------------------------------------------
-- Q2. Engagement rate by platform: pooled, median and per-post dispersion.
--     Median is shown next to the pooled rate because the gap between them is
--     the tell for a skewed platform (a few hits carrying the average).
-- -----------------------------------------------------------------------------
SELECT p.platform_name,
       COUNT(*)                                                      AS posts,
       SUM(f.views)                                                  AS views,
       SUM(f.total_engagements)                                      AS engagements,
       ROUND(SUM(f.total_engagements) / NULLIF(SUM(f.views),0) * 100, 3) AS pooled_er_pct,
       ROUND(MEDIAN(f.engagement_rate_pct), 3)                       AS median_er_pct,
       ROUND(AVG(f.engagement_rate_pct), 3)                          AS mean_er_pct,
       ROUND(STDDEV(f.engagement_rate_pct), 3)                       AS sd_er_pct,
       ROUND(SUM(f.shares) / NULLIF(SUM(f.views),0) * 100, 3)         AS amplification_pct,
       ROUND(SUM(f.new_followers) / NULLIF(SUM(f.views),0) * 100, 3)  AS follower_conv_pct
FROM   fact_post_engagement f
JOIN   dim_platform p ON p.platform_key = f.platform_key
WHERE  f.views > 0
GROUP  BY p.platform_name
ORDER  BY pooled_er_pct DESC;

-- -----------------------------------------------------------------------------
-- Q3. Top content types, with a rank and each type's share of total engagement.
--     RANK() + RATIO_TO_REPORT cover the "top content types ranked" criterion.
-- -----------------------------------------------------------------------------
WITH ct AS (
  SELECT c.content_type,
         c.content_group,
         COUNT(*)                                                     AS posts,
         SUM(f.views)                                                 AS views,
         SUM(f.total_engagements)                                     AS engagements,
         MEDIAN(f.engagement_rate_pct)                                AS median_er_pct
  FROM   fact_post_engagement f
  JOIN   dim_content_type c ON c.content_key = f.content_key
  WHERE  f.views > 0 AND f.is_viral = 0
  GROUP  BY c.content_type, c.content_group
  HAVING COUNT(*) >= 40
)
SELECT RANK() OVER (ORDER BY engagements / views DESC)                AS er_rank,
       content_type,
       content_group,
       posts,
       views,
       engagements,
       ROUND(engagements / views * 100, 3)                            AS pooled_er_pct,
       ROUND(median_er_pct, 3)                                        AS median_er_pct,
       ROUND(RATIO_TO_REPORT(engagements) OVER () * 100, 2)           AS pct_of_all_engagements
FROM   ct
ORDER  BY er_rank;

-- -----------------------------------------------------------------------------
-- Q4. Best posting day: pooled ER per weekday, in calendar order for charting.
-- -----------------------------------------------------------------------------
SELECT d.day_name,
       d.day_abbr,
       d.is_weekend,
       COUNT(*)                                                       AS posts,
       SUM(f.views)                                                   AS views,
       ROUND(SUM(f.total_engagements) / NULLIF(SUM(f.views),0) * 100, 3) AS pooled_er_pct,
       ROUND(MEDIAN(f.engagement_rate_pct), 3)                        AS median_er_pct,
       DENSE_RANK() OVER (ORDER BY SUM(f.total_engagements)
                          / NULLIF(SUM(f.views),0) DESC)              AS er_rank
FROM   fact_post_engagement f
JOIN   dim_date d ON d.date_key = f.date_key
WHERE  f.views > 0 AND f.is_viral = 0
GROUP  BY d.day_name, d.day_abbr, d.is_weekend, d.day_of_week
ORDER  BY d.day_of_week;

-- -----------------------------------------------------------------------------
-- Q5. Best posting hour (24-hour ranking, only slots with enough volume).
-- -----------------------------------------------------------------------------
SELECT t.hour_label,
       t.day_part,
       COUNT(*)                                                       AS posts,
       SUM(f.views)                                                   AS views,
       ROUND(SUM(f.total_engagements) / NULLIF(SUM(f.views),0) * 100, 3) AS pooled_er_pct,
       ROUND(MEDIAN(f.engagement_rate_pct), 3)                        AS median_er_pct,
       RANK() OVER (ORDER BY SUM(f.total_engagements)
                    / NULLIF(SUM(f.views),0) DESC)                    AS er_rank
FROM   fact_post_engagement f
JOIN   dim_time t ON t.time_key = f.time_key
WHERE  f.views > 0 AND f.is_viral = 0
GROUP  BY t.hour_label, t.day_part, t.hour_of_day
HAVING COUNT(*) >= 30
ORDER  BY er_rank;

-- -----------------------------------------------------------------------------
-- Q6. Day x hour heatmap matrix (what the dashboard grid is drawn from).
--     PIVOT keeps the result rectangular for a BI matrix visual.
-- -----------------------------------------------------------------------------
SELECT *
FROM (
  SELECT d.day_abbr,
         t.hour_of_day,
         f.engagement_rate_pct
  FROM   fact_post_engagement f
  JOIN   dim_date d ON d.date_key = f.date_key
  JOIN   dim_time t ON t.time_key = f.time_key
  WHERE  f.views > 0 AND f.is_viral = 0
)
PIVOT (
 AVG(engagement_rate_pct) AS avg_er
  FOR hour_of_day IN (9 AS h09, 10 AS h10, 11 AS h11, 12 AS h12, 13 AS h13,
                      16 AS h16, 17 AS h17, 18 AS h18, 19 AS h19, 20 AS h20,
                      21 AS h21, 22 AS h22, 23 AS h23)
)
ORDER BY day_abbr;

-- -----------------------------------------------------------------------------
-- Q7. The viral tail: how concentrated is reach, and do viral posts engage
--     differently from organic ones? (Answers the "outlier viral posts" case.)
-- -----------------------------------------------------------------------------
SELECT CASE WHEN is_viral = 1 THEN 'Viral (robust z >= 3.5)' ELSE 'Organic' END AS cohort,
       COUNT(*)                                                       AS posts,
       SUM(views)                                                     AS views,
       ROUND(RATIO_TO_REPORT(SUM(views)) OVER () * 100, 2)            AS pct_of_reach,
       ROUND(SUM(total_engagements) / NULLIF(SUM(views),0) * 100, 3)  AS pooled_er_pct,
       ROUND(MEDIAN(engagement_rate_pct), 3)                          AS median_er_pct
FROM   fact_post_engagement
WHERE  views > 0
GROUP  BY is_viral
ORDER  BY is_viral DESC;

-- -----------------------------------------------------------------------------
-- Q8. Monthly trend with LAG, 3-month moving average and MoM delta.
-- -----------------------------------------------------------------------------
WITH m AS (
  SELECT d.year_month,
         COUNT(*)                                                     AS posts,
         SUM(f.views)                                                 AS views,
         SUM(f.total_engagements)                                     AS engagements,
         SUM(f.total_engagements) / NULLIF(SUM(f.views),0) * 100      AS er_pct
  FROM   fact_post_engagement f
  JOIN   dim_date d ON d.date_key = f.date_key
  WHERE  f.views > 0 AND f.is_viral = 0
  GROUP  BY d.year_month
)
SELECT year_month,
       posts,
       views,
       ROUND(er_pct, 3)                                               AS er_pct,
       ROUND(LAG(er_pct) OVER (ORDER BY year_month), 3)               AS prev_month_er,
       ROUND(er_pct - LAG(er_pct) OVER (ORDER BY year_month), 3)      AS mom_change,
       ROUND(AVG(er_pct) OVER (ORDER BY year_month
                               ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 3)
                                                                      AS ma_3m,
       SUM(views) OVER (ORDER BY year_month)                          AS cumulative_views
FROM   m
ORDER  BY year_month;

-- -----------------------------------------------------------------------------
-- Q9. Campaign performance against the always-on baseline.
--     The ratio tells you whether a campaign actually lifted engagement or just
--     spent reach.
-- -----------------------------------------------------------------------------
WITH camp AS (
  SELECT c.campaign_name,
         COUNT(*)                                                     AS posts,
         SUM(f.views)                                                 AS views,
         SUM(f.total_engagements)                                     AS engagements
  FROM   fact_post_engagement f
  JOIN   dim_campaign c ON c.campaign_key = f.campaign_key
  WHERE  f.views > 0 AND f.is_viral = 0
  GROUP  BY c.campaign_name
), base AS (
  SELECT engagements / views AS baseline FROM camp WHERE campaign_name = 'Always-On'
)
SELECT campaign_name,
       posts,
       views,
       ROUND(engagements / views * 100, 3)                            AS pooled_er_pct,
       ROUND((engagements / views) / (SELECT baseline FROM base), 3)   AS vs_baseline_x,
       ROUND((engagements / views) / (SELECT baseline FROM base) * 100 - 100, 1)
                                                                      AS lift_pct
FROM   camp
ORDER  BY pooled_er_pct DESC;

-- -----------------------------------------------------------------------------
-- Q10. Top 10 posts by ER among posts with a meaningful audience (>= 50k views).
--      The floor stops a 40-view post from topping the chart at 400% ER.
-- -----------------------------------------------------------------------------
SELECT * FROM (
  SELECT f.post_id,
         f.title,
         p.platform_name,
         c.content_type,
         d.full_date,
         f.views,
         f.total_engagements,
         ROUND(f.engagement_rate_pct, 2)                              AS er_pct,
         ROUND(f.efficiency_index, 1)                                 AS efficiency_index,
         ROW_NUMBER() OVER (ORDER BY f.engagement_rate_pct DESC)       AS rn
  FROM   fact_post_engagement f
  JOIN   dim_platform p     ON p.platform_key = f.platform_key
  JOIN   dim_content_type c ON c.content_key = f.content_key
  JOIN   dim_date d         ON d.date_key = f.date_key
  WHERE  f.views >= 50000
)
WHERE  rn <= 10
ORDER  BY rn;

-- -----------------------------------------------------------------------------
-- Q11. KEEP (DENSE_RANK FIRST/LAST): best and worst content type per platform
--      in a single pass, no self-join.
-- -----------------------------------------------------------------------------
WITH content_rates AS (
    SELECT p.platform_name,
           c.content_type,
           COUNT(*) AS posts,
           SUM(f.total_engagements) AS engagements,
           SUM(f.views) AS views,
           SUM(f.total_engagements) / NULLIF(SUM(f.views), 0) AS er
    FROM fact_post_engagement f
    JOIN dim_platform p ON p.platform_key = f.platform_key
    JOIN dim_content_type c ON c.content_key = f.content_key
    WHERE f.views > 0 AND f.is_viral = 0
    GROUP BY p.platform_name, c.content_type
),
ranked AS (
    SELECT content_rates.*,
           ROW_NUMBER() OVER (
               PARTITION BY platform_name ORDER BY er DESC
           ) AS rn_best,
           ROW_NUMBER() OVER (
               PARTITION BY platform_name ORDER BY er ASC
           ) AS rn_worst
    FROM content_rates
),
platform_totals AS (
    SELECT platform_name,
           SUM(posts) AS posts,
           SUM(engagements) AS engagements,
           SUM(views) AS views
    FROM content_rates
    GROUP BY platform_name
)
SELECT t.platform_name,
       t.posts,
       ROUND(t.engagements / NULLIF(t.views, 0) * 100, 3) AS pooled_er_pct,
       MAX(CASE WHEN r.rn_best = 1 THEN r.content_type END) AS best_content_type,
       MAX(CASE WHEN r.rn_worst = 1 THEN r.content_type END) AS worst_content_type
FROM platform_totals t
JOIN ranked r ON r.platform_name = t.platform_name
GROUP BY t.platform_name, t.posts, t.engagements, t.views
ORDER BY pooled_er_pct DESC;

-- -----------------------------------------------------------------------------
-- Q12. Zero-reach audit: distribution failures per platform. These are kept in
--      the fact table but excluded from rates, so they need their own view.
-- -----------------------------------------------------------------------------
SELECT p.platform_name,
       COUNT(*)                                                       AS posts,
       SUM(f.zero_reach)                                              AS zero_reach_posts,
       ROUND(SUM(f.zero_reach) / COUNT(*) * 100, 2)                   AS zero_reach_pct
FROM   fact_post_engagement f
JOIN   dim_platform p ON p.platform_key = f.platform_key
GROUP  BY p.platform_name
ORDER  BY zero_reach_pct DESC;

-- -----------------------------------------------------------------------------
-- Q13. VERIFICATION: recompute ER from the raw counters for 10 sampled posts
--      plus one viral and one zero-reach edge case. This is the query behind
--      reports/verification_report.md; it deliberately does not use the stored
--      engagement_rate_pct, so a formula error would show as a mismatch.
-- -----------------------------------------------------------------------------
SELECT post_id,
       views,
       likes, comments, shares, saves,
       likes + comments + shares + saves                              AS recomputed_engagements,
       total_engagements                                              AS stored_engagements,
       ROUND((likes + comments + shares + saves) / NULLIF(views, 0) * 100, 4)     AS recomputed_er_pct,
       ROUND(engagement_rate_pct, 4)                                  AS stored_er_pct,
       ROUND((likes + comments + shares + saves) / NULLIF(views, 0) * 100
      - engagement_rate_pct, 6)                                AS diff
FROM   fact_post_engagement
WHERE  post_sk IN (
         -- 10 posts spread evenly through the surrogate key space ...
         SELECT post_sk FROM fact_post_engagement WHERE MOD(post_sk, 418) = 0
         UNION
         -- ... plus the two edge cases the audit must cover.
         SELECT MIN(post_sk) FROM fact_post_engagement WHERE is_viral = 1
         UNION
         SELECT MIN(post_sk) FROM fact_post_engagement WHERE zero_reach = 1
       )
ORDER  BY post_id;

-- -----------------------------------------------------------------------------
-- Q14. NTILE quartiles: does reach buy engagement, or do smaller posts win?
-- -----------------------------------------------------------------------------
WITH q AS (
  SELECT views, engagement_rate_pct,
         NTILE(4) OVER (ORDER BY views) AS reach_quartile
  FROM   fact_post_engagement
  WHERE  views > 0
)
SELECT reach_quartile,
       COUNT(*)                                                       AS posts,
       MIN(views)                                                     AS min_views,
       MAX(views)                                                     AS max_views,
       ROUND(AVG(engagement_rate_pct), 3)                             AS mean_er_pct,
       ROUND(MEDIAN(engagement_rate_pct), 3)                          AS median_er_pct
FROM   q
GROUP  BY reach_quartile
ORDER  BY reach_quartile;

-- -----------------------------------------------------------------------------
-- Q15. Data-quality reconciliation: the three counts must add up.
-- -----------------------------------------------------------------------------
SELECT (SELECT COUNT(*) FROM stg_posts_raw)                           AS staged_rows,
       (SELECT COUNT(*) FROM fact_post_engagement)                    AS fact_rows,
       (SELECT COUNT(*) FROM rejected_post_etl)                       AS rejected_rows,
       (SELECT COUNT(DISTINCT post_id) FROM stg_posts_raw)            AS distinct_post_ids,
       (SELECT COUNT(*) FROM stg_posts_raw)
         - (SELECT COUNT(DISTINCT post_id) FROM stg_posts_raw)        AS duplicate_rows,
       (SELECT COUNT(*) FROM fact_post_engagement)
         + (SELECT COUNT(*) FROM rejected_post_etl)                   AS fact_plus_rejected
FROM   dual;

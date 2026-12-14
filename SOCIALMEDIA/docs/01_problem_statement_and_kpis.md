# 01 — Problem Statement and KPI Definitions

**Project:** Social Media Engagement Analysis
**Organisation (fictional):** Apex Arena Media — a sports and entertainment publisher running four channels: YouTube, Instagram, TikTok and X
**Analyst deliverable owner:** Data Analyst, II Year project list, project 24
**Period analysed:** 2025-01-01 → 2026-11-30 (23 months, 4,185 published posts)

---

## 1. Problem statement

Apex Arena Media publishes roughly **42 posts per week** across four platforms, but
publishing decisions are made on gut feel: whoever is on shift posts whatever is
ready, whenever it is ready. Nobody can answer three questions that decide whether
the next quarter's content budget is spent well:

1. **Is engagement going up or down** once we remove the handful of freak viral hits?
2. **Which content types actually earn engagement** per view, rather than just
   generating reach?
3. **When should we publish** — which weekday and hour gives a post the best chance
   of being engaged with, on each platform?

The raw export cannot answer these as received. It contains posts with zero views,
posts that were deleted after publication, a small number of extreme viral
outliers, duplicate rows, four different timestamp formats, platform names typed
five different ways, and counters exported as text (`12.4k`) or as impossible
values (more engagement than views). Averaging or summing this file naively
produces a number that is wrong in ways nobody can see.

**Objective:** turn the raw export into a governed star schema, define engagement
once and only once, and publish a dashboard that answers the three questions with
numbers a content lead can act on — while proving that the data problems were
handled deliberately rather than by dropping inconvenient rows.

---

## 2. Scope

**In scope**

- Post-level cleaning, validation and quarantine of the 2025-01-01..2026-11-30 export.
- Engagement-rate definition, per post, per platform, per content type, per slot.
- Scheduling analysis: best weekday and hour, viral outliers excluded.
- Viral-outlier detection and its effect on reach and on averages.
- Data-quality register of every rejected row and the reason it was rejected.
- Star-schema model, Oracle SQL layer, Power BI / dashboard reporting layer.

**Out of scope (stated, not forgotten)**

- Paid media / ad spend: no cost column exists, so no ROI is claimed.
- Sentiment or text analysis of comments: only counts are exported.
- Attribution to ticket sales or subscriptions: no conversion data.
- Follower-base growth modelling: follower snapshots are per post, not a time series.
- Real-time ingestion: the analysis is a batch snapshot.

---

## 3. KPI definitions

Every KPI below is implemented identically in Python (`scripts/clean_data.py`),
Oracle SQL (`sql/03_analysis_queries.sql`, `sql/04_views.sql`) and DAX
(`powerbi/measures.dax`). The single source of truth for the rate is the
`pkg_engagement.f_engagement_rate` function and its Python twin.

| KPI | Definition | Denominator rule | Why this definition |
|---|---|---|---|
| **Engagement** | `likes + comments + shares + saves` | — | All four are deliberate audience actions; link clicks and profile visits are excluded because they measure traffic, not engagement. |
| **Engagement Rate (ER)** | `engagement / views × 100` | `views > 0`; NULL when `views = 0` | Per-view, so a 12M-view post does not automatically "win". |
| **Pooled ER** | `Σ engagement / Σ views × 100` | posts with `views > 0` in the slice | Weighted by audience, so the number is the rate the *average viewer* produced. The alternative (mean of post rates) lets a 200-view post outvote a 2M-view post. |
| **Median post ER** | Median of per-post ER | posts with `views > 0` | Reported next to pooled ER: a large gap between them is the signature of a skewed distribution. |
| **Amplification rate** | `shares / views × 100` | `views > 0` | Shares are the only counter that recruits new audience rather than reacting to existing audience. |
| **Save rate** | `saves / views × 100` | `views > 0` | Intent signal: saves are what a viewer plans to come back to. |
| **Follower conversion** | `new_followers / views × 100` | `views > 0` | Ties reach to the asset the business actually keeps. |
| **Viral post** | Robust z-score of `log10(views)` ≥ **3.5** using median/MAD | posts with `views > 0` | A mean-based threshold is inflated by the very outliers it is meant to find. Median/MAD keeps the fence conservative: ~1.65M views in this dataset. |
| **Efficiency Index** | `post ER / platform median ER × 100` | platform median ER over reachable posts | Makes a 3% X post and a 10% TikTok post comparable: 100 = exactly typical for its own platform. |
| **Zero-reach post** | `views = 0` after cleaning | — | Kept in volume counts, never a denominator. A distribution failure is information, not noise. |
| **Best posting day / hour** | Weekday / hour with the highest **pooled ER**, organic posts only, minimum 50 posts (day) or 30 posts (hour) | — | Viral posts are excluded because they are not schedulable — no content lead can decide to "go viral on Tuesday". Volume minimums stop a 3-post slot from winning by luck. |

### Why ER and not "engagement volume"

Volume ranks *distribution*, ER ranks *resonance*. A platform can win on volume
because it has the largest audience while losing on ER, which is the finding in
§5 of the insights summary. Both are shown; only one drives the ranking of
content types.

---

## 4. Acceptance criteria (from the project brief) and where each is proven

| Acceptance criterion | How it is met | Evidence |
|---|---|---|
| Engagement-rate formula documented and correct | One definition, three implementations, 10 posts recomputed from raw counters | `docs/01` §3, `reports/verification_report.md` check A1 (`max diff 0.00000000 pp`) |
| Best posting day and hour found | Pooled ER by weekday and hour, viral excluded, minimum volume | Sunday 10.28%, 21:00 9.95% — `reports/kpi_metrics.json`, verification B1/B2 |
| Top content types ranked | Pooled ER ranking with rank + share of engagement | Meme & Reaction 13.83% → Match Preview 6.00%, `sql/03` Q3, `docs/03` |
| Zero views handled | Kept, flagged `zero_reach`, never a denominator | 25 posts, verification A2/E1 |
| Deleted posts handled | Quarantined with reason, excluded from analysis | 26 posts, verification E2 |
| Outlier viral posts handled | Labelled via robust z, excluded from schedule analysis only | 10 posts, 14.15% of reach, verification E3 |

---

## 5. Stakeholders and the decisions this project supports

| Stakeholder | Question they ask | What this project gives them |
|---|---|---|
| Head of Content | "What should we make more of?" | Content-type ranking by ER, with volume floors so a lucky series cannot top the chart. |
| Social Media Manager | "When do we post?" | Weekday × hour heatmap and a best-slot recommendation, viral excluded. |
| Platform owner | "Is TikTok actually worth the effort?" | Per-platform pooled ER, median ER, amplification and follower conversion side by side. |
| Campaign owner | "Did the Playoffs campaign work?" | Campaign ER against the always-on baseline, with lift in percentage points. |
| Data/BI engineer | "Can I trust the numbers?" | Quarantine register, reconciliation identity, 21 automated checks, star schema with constraints. |

---

## 6. Assumptions

1. **Views are the audience base.** Impressions are recorded separately but are not
   the denominator; an impression is a served unit, not a person who watched.
2. **Missing engagement counters mean zero.** Platform APIs omit zero-valued
   counters rather than sending `0`. Affected posts are flagged
   (`imputed_engagement`) so the assumption is auditable.
3. **Deleted means gone.** A post whose content was removed can no longer be
   evaluated for content performance, so it is excluded from analysis and kept in
   the register. This creates a known downward bias in campaign totals, documented
   as a residual risk.
4. **A post belongs to one platform, one content type and one campaign.** No
   cross-posting expansion; the export is post-level per platform.
5. **Local timezone.** Timestamps are treated as the publisher's local time; the
   hour analysis is therefore about local publishing windows, not global
   audience peaks.

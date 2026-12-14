# 03 — Insights Summary

**Window:** 2025-01-01 → 2026-11-30 · **Posts analysed:** 4,185 · **Total views:** 317.65M · **Total engagements:** 32.17M
**Headline engagement rate:** **10.13%** pooled (all posted reach) · **9.44%** organic (viral outliers excluded) · **6.76%** median post

Every number below is reproducible from `reports/kpi_metrics.json`, `data/processed/posts_clean.csv`
and the queries in `sql/03_analysis_queries.sql`. Percentages are pooled rates
(Σ engagements ÷ Σ views), not averages of post rates.

---

## 1. Engagement is healthy but flat — the story is composition, not growth

| Measure | Value |
|---|---|
| Pooled ER, 2025-01 | 9.20% |
| Pooled ER, 2026-11 | 9.63% |
| Change over 23 months | **+0.43 pp** |
| Peak month | 2025-04 at **10.50%** |
| Trough month | 2025-09 at **8.38%** |
| Worst quarter-on-quarter move | 2025 Q2 → Q3: **−1.31 pp** |

Twenty-three months of publishing produced a 0.43 pp improvement in engagement
rate — inside the month-to-month noise. The feed is not getting better at
engagement; it is getting *bigger*. That matters because a flat rate on growing
reach still grows engagement volume, which can hide a weakening content mix.

**So what:** stop reading total engagements as a health metric. It rises with
volume by construction. The monthly ER line in the dashboard is the honest signal,
and it is flat.

**Action:** set the next quarter's target on ER, not on engagement volume, and
review the 2025 Q3 dip against the content mix that quarter.

---

## 2. The best posting window is Sunday evening — and it is worth about 20% more engagement per view

| Weekday | Pooled ER | | Hour | Pooled ER |
|---|---|---|---|---|
| **Sunday** | **10.28%** | | **21:00** | **9.95%** |
| Saturday | 9.88% | | 18:00 | 9.92% |
| Friday | 9.69% | | 20:00 | 9.65% |
| Wednesday | 9.20% | | 12:00 | 9.62% |
| Thursday | 9.07% | | 19:00 | 9.52% |
| Tuesday | 8.86% | | 11:00 | 8.75% |
| **Monday** | **8.50%** | | **10:00** | **8.12%** |

- Sunday beats Monday by **1.78 pp (+21%)**.
- Weekend posts pooled **10.07%** against **9.08%** on weekdays (+0.99 pp).
- Evening posts (19:00–22:00) pooled **9.64%** against **8.73%** for 09:00–11:00 (+0.91 pp).
- The 21:00 slot wins on 572 posts, so it is not a small-sample artefact (the
  minimum is 30 posts per hourly slot, 50 per weekday).

**So what:** the current schedule treats all publishing hours as equal. The
morning window (08:00–11:00) is measurably the weakest and consumes a real share
of production effort.

**Action:** move two weekday morning posts per week into the 20:00–21:00 window,
especially Saturday/Sunday, and keep the 10:00 slot only for time-critical news
(team sheets, kick-off info) where immediacy beats engagement.

**Caveat, stated plainly:** this is an association across 23 months, not a
controlled experiment. The weekend effect is confounded with match days and with
content mix (more highlights and memes are published at weekends). The dashboard's
heatmap does not control for content type; the content ranking in §3 does.

---

## 3. Memes and polls earn engagement; previews and interviews earn reach that nobody touches

| Rank | Content type | Organic posts | Pooled ER | vs worst |
|---|---|---|---|---|
| 1 | **Meme & Reaction** | 607 | **13.83%** | 2.3× |
| 2 | Fan Poll | 617 | 11.26% | 1.9× |
| 3 | Match Highlight | 708 | 10.63% | 1.8× |
| 4 | Behind the Scenes | 510 | 9.23% | 1.5× |
| 5 | Podcast Clip | 474 | 8.08% | 1.3× |
| 6 | Player Interview | 597 | 7.09% | 1.2× |
| 7 | **Match Preview** | 627 | **6.00%** | 1.0× |

The top and bottom of the ranking differ by **7.83 pp** — a bigger gap than the
entire weekday effect (1.78 pp) and the entire hour effect (1.83 pp) combined.
Content type is the strongest lever in the data, not timing.

**So what:** preview posts are not failing at distribution — they are the second
most-produced type. They are failing at resonance: they are read for information
and then abandoned. The cheapest engagement win available is reallocating
production away from previews toward memes, polls and highlights.

**Action:** shift ~15% of preview volume to Meme & Reaction and Fan Poll, keep
previews as a single consolidated matchday post, and A/B the same fixture with a
meme-first vs preview-first treatment.

**Caveat:** ER measures engagement per view, not strategic value. A preview may
still drive ticket clicks (link clicks are in the dataset but deliberately outside
the ER definition). Read this ranking next to whatever conversion data the
business has.

---

## 4. TikTok does the heavy lifting; X is a rounding error

| Platform | Posts (organic) | Views (organic) | Pooled ER | Share of all reach |
|---|---|---|---|---|
| **TikTok** | 1,023 | 152.4M | **11.12%** | 57.7% |
| Instagram | 1,242 | 69.2M | 8.09% | 23.1% |
| YouTube | 1,037 | 41.3M | 6.95% | 16.2% |
| X | 836 | 9.1M | **3.08%** | 2.9% |

- TikTok delivers **57.7% of all views** and **66.3% of all engagements** from 25%
  of the post volume. Its pooled ER (11.12%) is 3.6× X's (3.08%).
- Instagram is the production leader (1,242 posts) but converts that effort into
  23.1% of reach and 18.7% of engagements.
- X produces 836 posts for 2.9% of reach and 0.9% of engagements.

**So what:** effort and return are inverted on X. If the platform is kept for
newsroom presence rather than audience growth, that is a legitimate decision — but
it should be a decision, not an accident of habit.

**Action:** cap X at a fixed daily cadence (news, line-ups, results) and stop
producing bespoke creative for it; redeploy that capacity to TikTok, where the
same creative earns 3.6× the engagement rate.

**Caveat:** platform ER bands are structurally different (TikTok's format invites
interaction), which is exactly why the Efficiency Index normalises each post
against its own platform median rather than comparing raw rates across platforms.

---

## 5. Ten posts carry 14% of all reach — and they also engage harder

| Cohort | Posts | Views | Pooled ER |
|---|---|---|---|
| Viral (robust z ≥ 3.5) | **10** (0.24%) | **44.94M** | **14.26%** |
| Organic | 4,150 | 272.71M | 9.44% |

- 10 posts = **14.15% of all views**.
- The average viral post reached **4.49M views** against **65.7k** for the average
  organic post — **68× reach**.
- Excluding them moves the headline from 10.13% to 9.44%: virality here is both
  reach *and* engagement, not empty reach.
- The largest single post (APX-02663, TikTok, Podcast Clip) reached **12.5M views**.

**So what:** reach is extremely concentrated, so any "average post" statistic
computed with viral posts included is describing an event that happens 10 times in
two years. This is why the schedule analysis excludes them: no one can schedule a
68× hit, but anyone can be misled by one.

**Action:** treat viral posts as a separate study (what was different about the ten?),
not as evidence about the normal feed, and never let a viral week reset the ER
baseline or the posting calendar.

**Method note:** the fence is a robust z-score of `log10(views)` with median/MAD, threshold 3.5, which puts the cut at ≈1.65M views. A mean/stdev fence would have been dragged upward by these same ten posts and flagged almost nothing.

---

## 6. Campaigns: the Playoffs lift engagement, the Season Launch dilutes it

| Campaign | Posts | Pooled ER | Lift vs Always-On |
|---|---|---|---|
| **Playoffs** | 716 | **10.29%** | **+9.5%** |
| Always-On (baseline) | 1,144 | 9.40% | — |
| Transfer Window | 1,387 | 9.40% | −0.0% |
| Awards Night | 161 | 9.20% | −2.1% |
| **Season Launch** | 742 | **8.78%** | **−6.6%** |

The Playoffs window is the only campaign that clearly beats the always-on baseline.
Season Launch — the biggest brand moment of the year — runs **6.6% below baseline**
on engagement rate, and Transfer Window's 1,387 posts (the largest volume of any
campaign) add nothing measurable.

**So what:** campaign volume is not campaign performance. Season Launch is
over-produced relative to its resonance, or under-creative relative to its volume.

**Action:** rebuild the Season Launch content plan around the formats that win in
§3 (memes, polls, highlights), and cut Transfer Window's post count rather than
its creative quality.

---

## 7. Data quality: 1.7% of the export could not be trusted, and that is now visible

| Issue | Count | Treatment |
|---|---|---|
| Rows in raw export | 4,269 | staged as text, nothing typed at load |
| Duplicate `post_id` rows | 12 | de-duplicated, most complete export kept |
| Deleted / removed posts | 26 | quarantined — content no longer exists |
| Negative counters | 15 | quarantined — true value not inferable |
| Unparseable timestamps | 6 | quarantined — never guessed |
| Outside the analysis window | 9 | quarantined |
| Engagement > views | 8 | quarantined — an ER above 100% is a measurement fault |
| Missing views | 8 | quarantined — no denominator |
| Zero-view posts | 25 | **kept and flagged**, excluded from denominators |
| Missing platform / content labels | 12 / 10 | mapped to `Unspecified`, excluded from rankings |
| Label variants normalised | 383 platform, 212 content | canonicalised, not dropped |
| Missing counters imputed as 0 | 28 | flagged `imputed_engagement` |

- Without these rules, the clean-looking export would have published **8 posts with
  an engagement rate above 100%** and 25 posts dragging every platform rate down.
- Zero-reach posts cluster on Instagram (10) — worth a platform-side investigation,
  since a published post with no views is a distribution failure, not a content failure.

**Action:** hand the quarantine register to the publishing team monthly; a deleted
or zero-reach post is an operational issue that analytics should not silently absorb.

---

## 8. What would change these conclusions

Honest limits of the analysis:

1. **No causal design.** Every finding here is an association in observational data.
   The Sunday/21:00 effect is confounded by match calendar and content mix. The
   defensible test is a scheduled experiment: hold content type constant across two
   slots for four weeks.
2. **Survivorship bias from deleted posts.** 26 posts were removed; if the worst
   performers were removed, published ER is overstated.
3. **Deleted campaign creative.** The Playoffs and Season Launch comparisons assume
   the surviving posts are representative of the campaign.
4. **Views are platform-reported.** A "view" is not defined identically across the
   four platforms; cross-platform ER comparisons are directionally useful, not exact.
   The Efficiency Index (post ER ÷ own-platform median) is the safe comparison.
5. **23 months, one brand.** Seasonal effects cannot be separated from year effects
   with less than two full annual cycles, and this window has one full cycle plus 11 months.

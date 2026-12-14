# Data-Quality Report — Social Media Engagement Analysis

**Source:** `data/raw/posts_raw.csv` (4,269 rows, 17 columns, 2025-01-01 → 2026-11-30)
**Produced by:** `scripts/clean_data.py`
**Analysed population:** 4,185 published posts
**Quarantined:** 72 posts (1.69% of the export) → `data/processed/rejected_posts.csv`

## 1. Issue inventory

| # | Issue (as named in the project brief) | Detected | Handling rule | Rows affected |
|---|---|---|---|---|
| 1 | Mixed timestamp formats (4 formats + unparseable values) | Format-by-format parse, `NaT` when nothing matches | Quarantine with `invalid_timestamp`; never guess a date | 6 |
| 2 | Zero-view posts | `views` = 0 after parsing | **Kept** in the fact table, flagged `zero_reach`; excluded from every rate denominator | 25 |
| 3 | Deleted / removed posts | `status` ∈ {Deleted, Removed, removed, Deleted} | **Excluded** from the fact table (content no longer exists), kept in the rejected register | 26 |
| 4 | Outlier viral posts | Robust z of `log10(views)` ≥ 3.5 (median = 4.6121, MAD = 0.3097) | **Kept**, flagged `is_viral`; schedule ranking excludes them, totals include them | 10 |
| 5 | Negative counters | Any of views / impressions / likes / comments / shares / saves < 0 | Quarantine (the true value cannot be inferred) | 15 |
| 6 | Engagement > views (impossible base) | `likes+comments+shares+saves > views` | Quarantine; an ER above 100% is a measurement fault, not a hit | 8 |
| 7 | Missing views | `views` null after parsing | Quarantine; denominator unknown, post unusable for rates | 8 |
| 8 | Posts outside the analysis window | Published before 2025-01-01 or after 2026-12-06 | Quarantine | 9 |
| 9 | Duplicate `post_id` (including 3 conflicting duplicates) | `post_id` repeated | Keep the export with the highest `impressions` (most complete); log removed rows | 12 |
| 10 | Platform label variants (case, spaces, `YT`, `IG`, `insta`, `twitter`, `Tik Tok`) | Lower-cased comparison against a canonical map | Normalised to 4 canonical platforms | 383 |
| 11 | Content-type label variants (double spaces, lower case, trailing space) | Whitespace-collapsed, case-insensitive match | Normalised to 7 canonical types | 212 |
| 12 | Numbers exported as `12.4k`, `1,240`, empty strings | Suffix/comma-aware parser | Parsed to numeric; unparseable → `NaN` and handled by rules 5-7 | — |
| 13 | Missing engagement counters | Individual counter null | Treated as 0 (API omits zeroes), flagged `imputed_engagement` | 28 |
| 14 | Missing platform / content type | Label absent | Mapped to `Unspecified`, kept in totals, excluded from rankings (`min_posts` filter) | 12 / 10 |

## 2. Quarantine register

| Quarantine reason | Rows |
|---|---|
| deleted post | 26 |
| duplicate post id rows removed | 12 |
| engagement exceeds views | 8 |
| invalid timestamp | 6 |
| missing views | 8 |
| negative counter | 15 |
| outside analysis window | 9 |

| Other logged corrections | Rows |
|---|---|
| engagement counters imputed as zero | 28 |

## 3. Volume reconciliation

| Stage | Rows |
|---|---|
| Rows in the raw export | 4,269 |
| After `post_id` de-duplication | 4,257 |
| Published, in-window, valid posts (fact table) | 4,185 |
| Quarantined (rejected register) | 72 |

The two last rows add up to the de-duplicated export, which is the reconciliation
check run by `scripts/verify_kpis.py`.

## 4. Residual risks

* **Deleted posts** leave a survivorship hole: the highest-engagement post of a
  campaign may have been removed, which biases totals downward. Flagged, not
  repairable.
* **Zero-reach posts** are real posts, not errors; including them in the
  denominator would drag every rate toward zero. They are reported separately as
  a distribution-failure signal (25 posts).
* **Viral posts are genuine**. They are labelled, not removed, because they drive
  the majority of reach (see insights summary) while being unusable for schedule
  optimisation.
* **Imputed counters** understate engagement by an unknown but small amount;
  affected posts are marked so any analysis can be re-run excluding them.

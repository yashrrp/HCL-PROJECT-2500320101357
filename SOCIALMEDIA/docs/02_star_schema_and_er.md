# 02 — ER Diagram and Star Schema

## 1. Model at a glance

Five conformed dimensions around one fact table. Grain: **one row per published
post**. The grain is the single most important line in this document — every KPI
in the project is only correct because nothing in the fact table is aggregated.

```
                        ┌─────────────────┐
                        │    DIM_DATE     │
                        │ date_key (PK)   │
                        │ full_date       │
                        │ year / quarter  │
                        │ month / week    │
                        │ day_name        │
                        │ is_weekend      │
                        └────────┬────────┘
                                 │
┌─────────────────┐     ┌────────┴──────────────────────────┐     ┌──────────────────┐
│  DIM_PLATFORM   │     │      FACT_POST_ENGAGEMENT        │     │ DIM_CONTENT_TYPE │
│ platform_key(PK)├─────┤ post_sk (PK)                     ├─────┤ content_key (PK) │
│ platform_name   │     │ post_id (UQ)                     │     │ content_type     │
└─────────────────┘     │ date_key     (FK) ───────────────┘     │ content_group    │
                        │ time_key     (FK)                     └──────────────────┘
┌─────────────────┐     │ platform_key (FK)                     ┌──────────────────┐
│    DIM_TIME     │     │ content_key  (FK)                     │  DIM_CAMPAIGN    │
│ time_key (PK)   ├─────┤ campaign_key (FK) ────────────────────┤ campaign_key(PK) │
│ hour_of_day     │     │                                   │   │ campaign_name    │
│ hour_label      │     │ views, impressions                │   └──────────────────┘
│ day_part        │     │ likes, comments, shares, saves    │
└─────────────────┘     │ total_engagements                 │
                        │ engagement_rate_pct  ← the KPI    │
                        │ amplification_rate_pct            │
                        │ save_rate_pct / view_rate_pct     │
                        │ follower_conversion_pct           │
                        │ efficiency_index                  │
                        │ is_viral / zero_reach / imputed   │
                        │ title, duration_sec               │
                        └───────────────────────────────────┘
```

### Mermaid version (renders on GitHub)

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_POST_ENGAGEMENT : "date_key"
    DIM_TIME ||--o{ FACT_POST_ENGAGEMENT : "time_key"
    DIM_PLATFORM ||--o{ FACT_POST_ENGAGEMENT : "platform_key"
    DIM_CONTENT_TYPE ||--o{ FACT_POST_ENGAGEMENT : "content_key"
    DIM_CAMPAIGN ||--o{ FACT_POST_ENGAGEMENT : "campaign_key"

    FACT_POST_ENGAGEMENT {
        number post_sk PK
        varchar post_id UK
        number date_key FK
        number time_key FK
        number platform_key FK
        number content_key FK
        number campaign_key FK
        number views
        number impressions
        number likes
        number comments
        number shares
        number saves
        number total_engagements
        number engagement_rate_pct "NULL when views = 0"
        number amplification_rate_pct
        number follower_conversion_pct
        number efficiency_index
        number is_viral "robust z >= 3.5"
        number zero_reach
        number imputed_engagement
    }
    DIM_DATE {
        number date_key PK
        date full_date
        number year
        number quarter
        varchar year_month
        varchar day_name
        number is_weekend
    }
    DIM_TIME {
        number time_key PK
        number hour_of_day
        varchar hour_label
        varchar day_part
    }
    DIM_PLATFORM {
        number platform_key PK
        varchar platform_name
    }
    DIM_CONTENT_TYPE {
        number content_key PK
        varchar content_type
        varchar content_group
    }
    DIM_CAMPAIGN {
        number campaign_key PK
        varchar campaign_name
    }
```

---

## 2. Table specifications

### FACT_POST_ENGAGEMENT — grain: one published post per row


| Column | Type | Null? | Rule |
|---|---|---|---|
| `post_sk` | NUMBER(10) | no | Surrogate key, PK. |
| `post_id` | VARCHAR2(40) | no | Natural key from the source, UNIQUE. |
| `date_key` | NUMBER(8) | no | `YYYYMMDD`, FK → DIM_DATE. |
| `time_key` | NUMBER(2) | no | Hour 0–23, FK → DIM_TIME. |
| `platform_key` | NUMBER(3) | no | FK → DIM_PLATFORM. |
| `content_key` | NUMBER(3) | no | FK → DIM_CONTENT_TYPE. |
| `campaign_key` | NUMBER(3) | no | FK → DIM_CAMPAIGN. |
| `views` / `impressions` | NUMBER(12) | no | ≥ 0 (CHECK). |
| `likes` / `comments` / `shares` / `saves` | NUMBER(12) | no | ≥ 0 (CHECK). |
| `total_engagements` | NUMBER(12) | no | Sum of the four counters; stored so every tool computes the same numerator. |
| `engagement_rate_pct` | NUMBER(9,4) | **yes** | NULL iff `views = 0`; otherwise 0–100 (CHECK). |
| `amplification_rate_pct` | NUMBER(9,4) | yes | shares / views × 100. |
| `save_rate_pct` | NUMBER(9,4) | yes | saves / views × 100. |
| `view_rate_pct` | NUMBER(9,4) | yes | views / impressions × 100. |
| `follower_conversion_pct` | NUMBER(9,4) | yes | new followers / views × 100. |
| `efficiency_index` | NUMBER(9,2) | yes | post ER / platform median ER × 100. |
| `is_viral` | NUMBER(1) | no | Robust z of log10(views) ≥ 3.5. |
| `zero_reach` | NUMBER(1) | no | `views = 0`. |
| `imputed_engagement` | NUMBER(1) | no | At least one counter was missing and treated as 0. |

Two constraints carry the project's logic into the database itself:

```sql
CONSTRAINT ck_fact_er_band CHECK (engagement_rate_pct IS NULL
                                  OR engagement_rate_pct BETWEEN 0 AND 100)
CONSTRAINT ck_fact_er_requires_views CHECK (views > 0 OR engagement_rate_pct IS NULL)
```

A loading job cannot insert a 400% engagement rate or a rate with no denominator.
The rules are therefore enforced by Oracle, not only by the Python that happens to
run first.

### Dimensions

| Dimension | Key | Members | Notes |
|---|---|---|---|
| `DIM_DATE` | `date_key` (YYYYMMDD) | 699 days | One row per calendar day (normalised to midnight — see verification check F6); date table in Power BI; hierarchy year → quarter → month → day. |
| `DIM_TIME` | `time_key` (hour) | 13 hours used | Hour grain, with `day_part` (Morning / Afternoon / Evening / Late Night) for coarse slicing. |
| `DIM_PLATFORM` | `platform_key` | 5 incl. Unspecified | Canonical names only; the five raw spellings are mapped during cleaning. |
| `DIM_CONTENT_TYPE` | `content_key` | 8 incl. Unspecified | `content_group` rolls seven editorial formats into Video / Interactive / Editorial / Audio-visual. |
| `DIM_CAMPAIGN` | `campaign_key` | 5 | `Always-On` is the baseline used for lift calculations. |

### Supporting tables

| Table | Purpose |
|---|---|
| `STG_POSTS_RAW` | Every source column as `VARCHAR2`. Nothing is typed, so no row can be lost to a format error; the messiest values are preserved as evidence. |
| `REJECTED_POST_ETL` | Quarantine register: one row per rejected post with the original offending string and a reason code. Never analysed, always auditable. |
| `POST_ENGAGEMENT_SUMMARY` | Aggregate table refreshed nightly by `pkg_engagement.p_refresh_summary`, so the dashboard's headline cards read one small table instead of scanning the fact. |

---

## 3. Why a star schema and not one flat table

1. **One grain, one truth.** A flat export invites "average of rates" mistakes and
   double counting when someone joins it to a second export.
2. **Slicers are free.** Platform, content type, campaign, date and hour are
   dimensions; Power BI slicers and drill-downs work without per-visual filters.
3. **Storage and speed.** Five small dimensions with integer keys let the 4,185-row
   fact sit behind indexes on `date_key`, `platform_key` and `time_key`; the summary
   table answers the headline cards in one read.
4. **The DQ register has a home.** Rejected rows are not deleted — they are a table,
   which is what makes the reconciliation identity (`fact + rejected = deduped`)
   checkable in SQL and in the verification harness.

---

## 4. Row-count reconciliation

| Stage | Rows | Where |
|---|---|---|
| Raw export as received | 4,269 | `data/raw/posts_raw.csv` → `STG_POSTS_RAW` |
| Duplicate `post_id` rows removed | −12 | keep the export with the highest impressions |
| Published, in-window, valid posts | **4,185** | `FACT_POST_ENGAGEMENT` |
| Quarantined with a reason | **72** | `REJECTED_POST_ETL` |
| Check | 4,185 + 72 = 4,257 = 4,269 − 12 | verified by check D1/D2 and by `sql/03` Q15 |

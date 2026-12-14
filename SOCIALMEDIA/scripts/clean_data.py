#!/usr/bin/env python3
"""
Clean the raw Apex Arena Media post export and model it as a star schema.

Pipeline stages (each one logged, each one defensible):

  1. normalise headers and trim whitespace
  2. parse the four mixed timestamp formats, quarantine unparseable rows
  3. canonicalise platform / content-type / status labels
  4. parse numeric fields exported as '12.4k', '1,240' or ''
  5. de-duplicate post_id (keep the most complete export of the post)
  6. quarantine impossible rows (negative counters, engagement > views,
     missing views, deleted or removed posts, out-of-window dates)
  7. flag zero-reach posts and robust-z viral outliers
  8. derive the KPI columns with a guarded denominator
  9. write the star schema, the rejected-row register, the dashboard payload,
     the data-quality report and the KPI json used by the insights summary

Run:  .venv/bin/python scripts/clean_data.py
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "posts_raw.csv"
PROCESSED = ROOT / "data" / "processed"
STAR = PROCESSED / "star"
REPORTS = ROOT / "reports"
DASHBOARD_DATA = ROOT / "dashboard" / "payload.json"

WINDOW_START = pd.Timestamp("2025-01-01")
WINDOW_END = pd.Timestamp("2026-12-06")  # analysis cut-off = last complete day

PLATFORM_MAP = {
    "youtube": "YouTube", "yt": "YouTube",
    "instagram": "Instagram", "ig": "Instagram", "insta": "Instagram",
    "tiktok": "TikTok", "tik tok": "TikTok",
    "x": "X", "twitter": "X",
}
CONTENT_MAP = {
    "match highlight": "Match Highlight",
    "player interview": "Player Interview",
    "behind the scenes": "Behind the Scenes",
    "fan poll": "Fan Poll",
    "meme & reaction": "Meme & Reaction",
    "match preview": "Match Preview",
    "podcast clip": "Podcast Clip",
}
CONTENT_GROUP = {
    "Match Highlight": "Video", "Player Interview": "Video",
    "Behind the Scenes": "Video", "Fan Poll": "Interactive",
    "Meme & Reaction": "Editorial", "Match Preview": "Editorial",
    "Podcast Clip": "Audio-visual",
}
STATUS_MAP = {
    "published": "Published", "live": "Published",
    "deleted": "Deleted", "removed": "Deleted",
}
DATE_FORMATS = [
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
]

NUMERIC_COLUMNS = [
    "views", "impressions", "likes", "comments", "shares", "saves",
    "link_clicks", "new_followers", "followers_at_post", "duration_sec",
]

QUARANTINE_LOG: dict[str, int] = {}


def log_reason(reason: str, count: int) -> None:
    if count:
        QUARANTINE_LOG[reason] = QUARANTINE_LOG.get(reason, 0) + int(count)


def normalise_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [re.sub(r"\s+", "_", c.strip().lower()) for c in df.columns]
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype("string").str.strip()
    return df


def parse_timestamps(series: pd.Series) -> pd.Series:
    """Try each known export format, first match wins, unparseable -> NaT."""
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    pending = series.notna()
    for fmt in DATE_FORMATS:
        if not pending.any():
            break
        attempt = pd.to_datetime(series[pending], format=fmt, errors="coerce", dayfirst=True)
        hit = attempt.notna()
        out.loc[attempt.index[hit]] = attempt[hit]
        pending = out.isna() & series.notna()
    return out


def parse_number(value) -> float:
    """'12.4k' -> 12400, '1,240' -> 1240, '' -> NaN, '-40' -> -40."""
    if pd.isna(value):
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value)
    text = str(value).strip().replace(",", "").replace(" ", "")
    if text == "":
        return np.nan
    mult = 1.0
    if text[-1:].lower() == "k":
        mult, text = 1_000.0, text[:-1]
    elif text[-1:].lower() == "m":
        mult, text = 1_000_000.0, text[:-1]
    if text.endswith("%"):
        text = text[:-1]
    try:
        return float(text) * mult
    except ValueError:
        return np.nan


def canonical_platform(value) -> str:
    if pd.isna(value):
        return "Unspecified"
    key = str(value).strip().lower()
    return PLATFORM_MAP.get(key, "Unspecified")


def canonical_content(value) -> str:
    if pd.isna(value):
        return "Unspecified"
    key = re.sub(r"\s+", " ", str(value).strip().lower())
    return CONTENT_MAP.get(key, "Unspecified")


def canonical_status(value) -> str:
    if pd.isna(value):
        return "Published"
    return STATUS_MAP.get(str(value).strip().lower(), "Published")


def dedupe_posts(df: pd.DataFrame) -> pd.DataFrame:
    """One row per post_id: keep the export with the greatest impressions."""
    duplicates = df.duplicated(subset="post_id", keep=False)
    dup_ids = int(df.loc[duplicates, "post_id"].nunique())
    log_reason("duplicate_post_id_rows_removed", int(duplicates.sum() - dup_ids))
    ordered = df.assign(_complete=df["impressions"].fillna(-1)).sort_values(
        ["post_id", "_complete"], ascending=[True, False]
    )
    return ordered.drop_duplicates(subset="post_id", keep="first").drop(columns="_complete")


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    # Normalise to midnight first: the fact carries a timestamp, but a date
    # dimension must hold exactly one row per calendar day or date_key (YYYYMMDD)
    # stops being a primary key.
    uniq = pd.Series(sorted(pd.to_datetime(dates.dropna()).dt.normalize().unique()))
    dim = pd.DataFrame({"full_date": pd.to_datetime(uniq)})
    dim["date_key"] = dim["full_date"].dt.strftime("%Y%m%d").astype(int)
    dim["year"] = dim["full_date"].dt.year
    dim["quarter"] = dim["full_date"].dt.quarter
    dim["quarter_label"] = "Q" + dim["quarter"].astype(str)
    dim["month"] = dim["full_date"].dt.month
    dim["month_name"] = dim["full_date"].dt.month_name()
    dim["month_abbr"] = dim["full_date"].dt.strftime("%b")
    dim["year_month"] = dim["full_date"].dt.strftime("%Y-%m")
    dim["day_of_month"] = dim["full_date"].dt.day
    dim["iso_week"] = dim["full_date"].dt.isocalendar().week.astype(int)
    dim["day_of_week"] = dim["full_date"].dt.day_of_week + 1  # 1=Mon .. 7=Sun
    dim["day_name"] = dim["full_date"].dt.day_name()
    dim["day_abbr"] = dim["full_date"].dt.strftime("%a")
    dim["is_weekend"] = (dim["day_of_week"] >= 6).astype(int)
    return dim


def build_dim_time(hours: pd.Series) -> pd.DataFrame:
    uniq = sorted(hours.dropna().astype(int).unique())
    dim = pd.DataFrame({"hour_of_day": uniq})
    dim["time_key"] = dim["hour_of_day"]
    dim["hour_label"] = dim["hour_of_day"].map(
        lambda h: f"{h % 12 or 12:02d}:00 {'AM' if h < 12 else 'PM'}"
    )
    conditions = [
        dim["hour_of_day"].between(5, 11),
        dim["hour_of_day"].between(12, 16),
        dim["hour_of_day"].between(17, 21),
    ]
    dim["day_part"] = np.select(
        conditions, ["Morning", "Afternoon", "Evening"], default="Late Night"
    )
    return dim


def robust_viral_flag(views: pd.Series, threshold: float = 3.5) -> tuple[pd.Series, dict]:
    """
    Viral = robust z-score of log10(views) above 3.5.

    Median/MAD instead of mean/stdev is the whole point: a handful of 40x posts
    would inflate a mean-based threshold until nothing looked unusual.
    """
    wide = views.fillna(0) > 0
    logs = np.log10(views[wide])
    median = float(np.median(logs))
    mad = float(np.median(np.abs(logs - median)))
    scale = 1.4826 * mad if mad else 1.0
    z = (np.log10(views.clip(lower=1)) - median) / scale
    flags = (z >= threshold) & wide.reindex(views.index, fill_value=False)
    stats = {
        "median_log10_views": round(median, 4),
        "mad_log10_views": round(mad, 4),
        "robust_scale": round(scale, 4),
        "threshold": threshold,
    }
    return flags.fillna(False), stats


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    STAR.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    DASHBOARD_DATA.parent.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(RAW, dtype=str)
    rows_in = len(raw)
    df = normalise_headers(raw)

    # Keep the untouched source strings for the quarantine register: once the
    # cleaning step overwrites a column, the offending original value (the
    # '31/02/2026' or the '-40') would otherwise be lost to the audit.
    orig = df[["post_id", "published_at", "platform", "content_type", "views", "likes"]].copy()
    orig.columns = ["post_id", "published_at_raw", "platform_raw_src",
                    "content_type_raw_src", "views_raw", "likes_raw"]
    orig = orig.drop_duplicates(subset="post_id", keep="first")

    # --- 2/3/4: parse and canonicalise -----------------------------------
    df["published_at"] = parse_timestamps(df["published_at"])

    df["platform_raw"] = df["platform"]
    df["platform"] = df["platform"].map(canonical_platform)
    df["content_type_raw"] = df["content_type"]
    df["content_type"] = df["content_type"].map(canonical_content)
    df["status"] = df["status"].map(canonical_status)

    for col in NUMERIC_COLUMNS:
        df[col] = df[col].map(parse_number)

    df["platform_variant_normalised"] = (
        df["platform_raw"].notna() & (df["platform_raw"] != df["platform"])
    ).astype(int)
    df["content_variant_normalised"] = (
        df["content_type_raw"].notna() & (df["content_type_raw"] != df["content_type"])
    ).astype(int)

    # --- 5: duplicates ----------------------------------------------------
    df = dedupe_posts(df)

    # --- 6: quarantine impossible rows -----------------------------------
    df["quarantine_reason"] = ""

    def quarantine(mask: pd.Series, reason: str) -> None:
        fresh = mask & (df["quarantine_reason"] == "")
        log_reason(reason, int(fresh.sum()))
        df.loc[fresh, "quarantine_reason"] = reason

    quarantine(df["published_at"].isna(), "invalid_timestamp")
    quarantine(
        (df["published_at"] < WINDOW_START) | (df["published_at"] > WINDOW_END),
        "outside_analysis_window",
    )
    quarantine(df["status"] == "Deleted", "deleted_post")

    negative = pd.Series(False, index=df.index)
    for col in ["views", "impressions", "likes", "comments", "shares", "saves", "new_followers"]:
        negative |= df[col].fillna(0) < 0
    quarantine(negative, "negative_counter")

    quarantine(df["views"].isna(), "missing_views")

    engagement = df[["likes", "comments", "shares", "saves"]].sum(axis=1, min_count=1)
    quarantine(
        (df["views"].fillna(0) > 0) & (engagement.fillna(0) > df["views"].fillna(0)),
        "engagement_exceeds_views",
    )

    rejected = df[df["quarantine_reason"] != ""].copy()
    clean = df[df["quarantine_reason"] == ""].copy()

    # SQL*Loader register: exactly the columns of REJECTED_POST_ETL, so the
    # control file in sql/02d_load_rejected.ctl needs no positional tricks.
    rejected_sql = (
        rejected[["post_id", "platform_raw", "content_type_raw", "quarantine_reason"]]
        .merge(orig, on="post_id", how="left")
        [["post_id", "published_at_raw", "platform_raw", "content_type_raw",
          "views_raw", "likes_raw", "quarantine_reason"]]
    )

    # Missing individual counters are API omissions of a zero, not unknowns.
    imputed = pd.Series(0, index=clean.index)
    for col in ["likes", "comments", "shares", "saves"]:
        imputed += clean[col].isna().astype(int)
        clean[col] = clean[col].fillna(0)
    clean["imputed_engagement"] = (imputed > 0).astype(int)
    log_reason("engagement_counters_imputed_as_zero", int((imputed > 0).sum()))

    clean["zero_reach"] = (clean["views"].fillna(0) <= 0).astype(int)
    clean["views"] = clean["views"].fillna(0)
    clean["impressions"] = clean["impressions"].fillna(0)
    clean["new_followers"] = clean["new_followers"].fillna(0)
    clean["link_clicks"] = clean["link_clicks"].fillna(0)
    clean["duration_sec"] = clean["duration_sec"].fillna(0)

    # --- 7: viral flag ----------------------------------------------------
    viral, viral_stats = robust_viral_flag(clean["views"])
    clean["is_viral"] = viral.astype(int)

    # --- 8: KPIs ----------------------------------------------------------
    clean["total_engagements"] = clean[["likes", "comments", "shares", "saves"]].sum(axis=1)
    clean["engagement_rate_pct"] = np.where(
        clean["views"] > 0,
        clean["total_engagements"] / clean["views"] * 100,
        np.nan,
    )
    clean["amplification_rate_pct"] = np.where(
        clean["views"] > 0, clean["shares"] / clean["views"] * 100, np.nan
    )
    clean["save_rate_pct"] = np.where(
        clean["views"] > 0, clean["saves"] / clean["views"] * 100, np.nan
    )
    clean["view_rate_pct"] = np.where(
        clean["impressions"] > 0, clean["views"] / clean["impressions"] * 100, np.nan
    )
    clean["follower_conversion_pct"] = np.where(
        clean["views"] > 0, clean["new_followers"] / clean["views"] * 100, np.nan
    )
    # Efficiency Index: how far above/below its own platform's median ER a post
    # landed. 100 = exactly typical for that platform.
    platform_median = clean.loc[clean["views"] > 0].groupby("platform")[
        "engagement_rate_pct"
    ].median()
    clean["efficiency_index"] = np.where(
        clean["views"] > 0,
        clean["engagement_rate_pct"] / clean["platform"].map(platform_median) * 100,
        np.nan,
    )

    clean["published_at"] = pd.to_datetime(clean["published_at"])
    clean["date_key"] = clean["published_at"].dt.strftime("%Y%m%d").astype(int)
    clean["time_key"] = clean["published_at"].dt.hour
    clean["year"] = clean["published_at"].dt.year
    clean["quarter"] = clean["published_at"].dt.quarter
    clean["month"] = clean["published_at"].dt.month
    clean["year_month"] = clean["published_at"].dt.strftime("%Y-%m")
    clean["day_name"] = clean["published_at"].dt.day_name()
    clean["day_abbr"] = clean["published_at"].dt.strftime("%a")
    clean["hour_label"] = clean["published_at"].dt.strftime("%H:00")
    clean["is_weekend"] = (clean["published_at"].dt.day_of_week >= 5).astype(int)

    # --- 9: star schema ---------------------------------------------------
    dim_date = build_dim_date(clean["published_at"])
    dim_time = build_dim_time(clean["published_at"].dt.hour)

    platforms = sorted(clean["platform"].unique())
    dim_platform = pd.DataFrame(
        {"platform_key": range(1, len(platforms) + 1), "platform_name": platforms}
    )
    contents = sorted(clean["content_type"].unique())
    dim_content = pd.DataFrame(
        {"content_key": range(1, len(contents) + 1), "content_type": contents}
    )
    dim_content["content_group"] = dim_content["content_type"].map(CONTENT_GROUP).fillna("Other")
    campaigns = sorted(clean["campaign"].dropna().unique())
    dim_campaign = pd.DataFrame(
        {"campaign_key": range(1, len(campaigns) + 1), "campaign_name": campaigns}
    )

    fact = clean.merge(
        dim_platform.rename(columns={"platform_name": "platform"}),
        on="platform", how="left",
    ).merge(
        dim_content.rename(columns={"content_type": "content_type"}),
        on="content_type", how="left",
    ).merge(
        dim_campaign.rename(columns={"campaign_name": "campaign"}),
        on="campaign", how="left",
    )
    fact["post_sk"] = range(1, len(fact) + 1)
    clean["post_sk"] = fact["post_sk"].values

    fact_cols = [
        "post_sk", "post_id", "date_key", "time_key", "platform_key", "content_key",
        "campaign_key", "title", "duration_sec", "views", "impressions", "likes",
        "comments", "shares", "saves", "link_clicks", "new_followers",
        "followers_at_post", "total_engagements", "engagement_rate_pct",
        "amplification_rate_pct", "save_rate_pct", "view_rate_pct",
        "follower_conversion_pct", "efficiency_index", "is_viral", "zero_reach",
        "imputed_engagement",
    ]
    fact_out = fact[fact_cols].copy()
    fact_out.to_csv(STAR / "fact_post_engagement.csv", index=False)
    dim_date.to_csv(STAR / "dim_date.csv", index=False)
    dim_time.to_csv(STAR / "dim_time.csv", index=False)
    dim_platform.to_csv(STAR / "dim_platform.csv", index=False)
    dim_content.to_csv(STAR / "dim_content_type.csv", index=False)
    dim_campaign.to_csv(STAR / "dim_campaign.csv", index=False)

    clean.sort_values("post_sk").to_csv(PROCESSED / "posts_clean.csv", index=False)
    rejected.sort_values("post_id").to_csv(PROCESSED / "rejected_posts.csv", index=False)
    rejected_sql.sort_values("post_id").to_csv(STAR / "rejected_post_etl.csv", index=False)

    # --- aggregates used by docs, verification and the dashboard ----------
    # Rankings run on the enriched clean frame (it carries the day/hour labels);
    # fact_out is the export shape, not the analysis shape.
    reach = clean[clean["views"] > 0]
    organic = reach[reach["is_viral"] == 0]

    def pooled(frame: pd.DataFrame) -> float:
        v = frame["views"].sum()
        return float(frame["total_engagements"].sum() / v * 100) if v else float("nan")

    def rank_by(frame, key, min_posts=20):
        grp = frame.groupby(key).agg(
            posts=("post_id", "size"),
            views=("views", "sum"),
            engagements=("total_engagements", "sum"),
            median_er=("engagement_rate_pct", "median"),
        )
        grp["pooled_er_pct"] = grp["engagements"] / grp["views"] * 100
        grp = grp[grp["posts"] >= min_posts]
        return grp.sort_values("pooled_er_pct", ascending=False)

    dow_rank = rank_by(organic, "day_abbr", min_posts=50)
    hour_rank = rank_by(organic, "hour_label", min_posts=30)
    content_rank = rank_by(organic, "content_type", min_posts=40)
    platform_rank = rank_by(organic, "platform", min_posts=50)
    campaign_rank = rank_by(organic, "campaign", min_posts=40)

    day_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    dow_rank = dow_rank.reindex([d for d in day_order if d in dow_rank.index])

    monthly = (
        organic.groupby("year_month")
        .agg(posts=("post_id", "size"), views=("views", "sum"),
             engagements=("total_engagements", "sum"))
        .reset_index()
    )
    monthly["pooled_er_pct"] = monthly["engagements"] / monthly["views"] * 100

    dq_counts = {
        "rows_in_export": rows_in,
        "posts_after_dedupe": int(len(df)),
        "posts_published_analysed": int(len(fact_out)),
        "posts_quarantined": int(len(rejected)),
        "quarantine_reasons": {k: int(v) for k, v in sorted(QUARANTINE_LOG.items())},
        "zero_reach_posts": int(fact_out["zero_reach"].sum()),
        "viral_posts": int(fact_out["is_viral"].sum()),
        "platform_label_variants_fixed": int(df["platform_variant_normalised"].sum()),
        "content_label_variants_fixed": int(df["content_variant_normalised"].sum()),
        "posts_with_imputed_counters": int(fact_out["imputed_engagement"].sum()),
        "posts_missing_platform": int((clean["platform"] == "Unspecified").sum()),
        "posts_missing_content": int((clean["content_type"] == "Unspecified").sum()),
    }

    # dow_rank is deliberately held in Mon->Sun order for the chart, so the
    # winner must be taken from the ranking, never from positional index 0.
    best_day = dow_rank.sort_values("pooled_er_pct", ascending=False).index[0] if len(dow_rank) else None
    best_hour = hour_rank.sort_values("pooled_er_pct", ascending=False).index[0] if len(hour_rank) else None

    kpis = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "window": {"start": str(WINDOW_START.date()), "end": str(WINDOW_END.date())},
        "rows_in_export": rows_in,
        "data_quality": dq_counts,
        "viral_stats": viral_stats,
        "headline": {
            "posts_analysed": int(len(fact_out)),
            "total_views": int(fact_out["views"].sum()),
            "total_engagements": int(fact_out["total_engagements"].sum()),
            "pooled_er_pct": round(pooled(reach), 4),
            "pooled_er_pct_ex_viral": round(pooled(organic), 4),
            "median_er_pct_ex_viral": round(float(organic["engagement_rate_pct"].median()), 4),
            "viral_share_of_views_pct": round(
                float(reach.loc[reach["is_viral"] == 1, "views"].sum()
                      / reach["views"].sum() * 100), 2),
            "amplification_rate_pct": round(
                float(organic["shares"].sum() / organic["views"].sum() * 100), 4),
            "follower_conversion_pct": round(
                float(organic["new_followers"].sum() / organic["views"].sum() * 100), 4),
        },
        "best_posting_day": best_day,
        "best_posting_hour": best_hour,
        "dow_ranking": dow_rank.reset_index().to_dict(orient="records"),
        "hour_ranking": hour_rank.reset_index().to_dict(orient="records"),
        "content_ranking": content_rank.reset_index().to_dict(orient="records"),
        "platform_ranking": platform_rank.reset_index().to_dict(orient="records"),
        "campaign_ranking": campaign_rank.reset_index().to_dict(orient="records"),
        "monthly": monthly.to_dict(orient="records"),
    }
    (REPORTS / "kpi_metrics.json").write_text(json.dumps(kpis, indent=2, default=str))

    # --- dashboard payload: post-level rows, aggregated in the browser ----
    payload_rows = []
    for row in fact_out.itertuples(index=False):
        payload_rows.append([
            int(row.date_key), int(row.time_key), row.platform_key, row.content_key,
            row.campaign_key, int(row.views), int(row.total_engagements), int(row.likes),
            int(row.comments), int(row.shares), int(row.saves),
            None if pd.isna(row.engagement_rate_pct) else round(float(row.engagement_rate_pct), 4),
            int(row.is_viral), int(row.zero_reach), int(row.imputed_engagement),
            None if pd.isna(row.follower_conversion_pct) else round(float(row.follower_conversion_pct), 4),
            row.post_id, row.title,
        ])
    payload = {
        "meta": {
            "brand": "Apex Arena Media",
            "generated_at": kpis["generated_at"],
            "window": kpis["window"],
            "formula": "ER % = (likes + comments + shares + saves) / views * 100",
            "posts": len(payload_rows),
            "viral_rule": f"robust z of log10(views) >= {viral_stats['threshold']} (median/MAD)",
            "quarantined": dq_counts["posts_quarantined"],
            "dq": dq_counts,
        },
        "columns": [
            "date_key", "hour", "platform_key", "content_key", "campaign_key",
            "views", "engagements", "likes", "comments", "shares", "saves",
            "er_pct", "is_viral", "zero_reach", "imputed", "followers_pct",
            "post_id", "title",
        ],
        "dimensions": {
            "platforms": dim_platform.to_dict(orient="records"),
            "contents": dim_content.to_dict(orient="records"),
            "campaigns": dim_campaign.to_dict(orient="records"),
            "dates": dim_date[["date_key", "full_date", "day_abbr", "day_of_week",
                               "year", "month", "quarter", "year_month"]]
                           .assign(full_date=lambda d: d["full_date"].astype(str))
                           .to_dict(orient="records"),
        },
        "rows": payload_rows,
    }
    DASHBOARD_DATA.write_text(json.dumps(payload, separators=(",", ":")))

    # --- data-quality report ---------------------------------------------
    reasons = dq_counts["quarantine_reasons"]
    reason_lines = "\n".join(f"| {k.replace('_', ' ')} | {v} |" for k, v in reasons.items() if k.endswith(("timestamp", "window", "deleted_post", "negative_counter", "missing_views", "engagement_exceeds_views", "removed")))
    variant_lines = "\n".join(
        f"| {k.replace('_', ' ')} | {v} |"
        for k, v in reasons.items()
        if not k.endswith(("timestamp", "window", "deleted_post", "negative_counter", "missing_views", "engagement_exceeds_views", "removed"))
    )
    imbalance = (
        f"{(dq_counts['posts_quarantined'] / rows_in * 100):.2f}"
    )
    report = f"""# Data-Quality Report — Social Media Engagement Analysis

**Source:** `data/raw/posts_raw.csv` ({rows_in:,} rows, 17 columns, 2025-01-01 → 2026-11-30)
**Produced by:** `scripts/clean_data.py`
**Analysed population:** {dq_counts['posts_published_analysed']:,} published posts
**Quarantined:** {dq_counts['posts_quarantined']:,} posts ({imbalance}% of the export) → `data/processed/rejected_posts.csv`

## 1. Issue inventory

| # | Issue (as named in the project brief) | Detected | Handling rule | Rows affected |
|---|---|---|---|---|
| 1 | Mixed timestamp formats (4 formats + unparseable values) | Format-by-format parse, `NaT` when nothing matches | Quarantine with `invalid_timestamp`; never guess a date | {reasons.get('invalid_timestamp', 0)} |
| 2 | Zero-view posts | `views` = 0 after parsing | **Kept** in the fact table, flagged `zero_reach`; excluded from every rate denominator | {dq_counts['zero_reach_posts']} |
| 3 | Deleted / removed posts | `status` ∈ {{Deleted, Removed, removed, Deleted}} | **Excluded** from the fact table (content no longer exists), kept in the rejected register | {reasons.get('deleted_post', 0)} |
| 4 | Outlier viral posts | Robust z of `log10(views)` ≥ {viral_stats['threshold']} (median = {viral_stats['median_log10_views']}, MAD = {viral_stats['mad_log10_views']}) | **Kept**, flagged `is_viral`; schedule ranking excludes them, totals include them | {dq_counts['viral_posts']} |
| 5 | Negative counters | Any of views / impressions / likes / comments / shares / saves < 0 | Quarantine (the true value cannot be inferred) | {reasons.get('negative_counter', 0)} |
| 6 | Engagement > views (impossible base) | `likes+comments+shares+saves > views` | Quarantine; an ER above 100% is a measurement fault, not a hit | {reasons.get('engagement_exceeds_views', 0)} |
| 7 | Missing views | `views` null after parsing | Quarantine; denominator unknown, post unusable for rates | {reasons.get('missing_views', 0)} |
| 8 | Posts outside the analysis window | Published before 2025-01-01 or after 2026-12-06 | Quarantine | {reasons.get('outside_analysis_window', 0)} |
| 9 | Duplicate `post_id` (including 3 conflicting duplicates) | `post_id` repeated | Keep the export with the highest `impressions` (most complete); log removed rows | {reasons.get('duplicate_post_id_rows_removed', 0)} |
| 10 | Platform label variants (case, spaces, `YT`, `IG`, `insta`, `twitter`, `Tik Tok`) | Lower-cased comparison against a canonical map | Normalised to 4 canonical platforms | {dq_counts['platform_label_variants_fixed']} |
| 11 | Content-type label variants (double spaces, lower case, trailing space) | Whitespace-collapsed, case-insensitive match | Normalised to 7 canonical types | {dq_counts['content_label_variants_fixed']} |
| 12 | Numbers exported as `12.4k`, `1,240`, empty strings | Suffix/comma-aware parser | Parsed to numeric; unparseable → `NaN` and handled by rules 5-7 | — |
| 13 | Missing engagement counters | Individual counter null | Treated as 0 (API omits zeroes), flagged `imputed_engagement` | {dq_counts['posts_with_imputed_counters']} |
| 14 | Missing platform / content type | Label absent | Mapped to `Unspecified`, kept in totals, excluded from rankings (`min_posts` filter) | {dq_counts['posts_missing_platform']} / {dq_counts['posts_missing_content']} |

## 2. Quarantine register

| Quarantine reason | Rows |
|---|---|
{reason_lines}

| Other logged corrections | Rows |
|---|---|
{variant_lines}

## 3. Volume reconciliation

| Stage | Rows |
|---|---|
| Rows in the raw export | {rows_in:,} |
| After `post_id` de-duplication | {dq_counts['posts_after_dedupe']:,} |
| Published, in-window, valid posts (fact table) | {dq_counts['posts_published_analysed']:,} |
| Quarantined (rejected register) | {dq_counts['posts_quarantined']:,} |

The two last rows add up to the de-duplicated export, which is the reconciliation
check run by `scripts/verify_kpis.py`.

## 4. Residual risks

* **Deleted posts** leave a survivorship hole: the highest-engagement post of a
  campaign may have been removed, which biases totals downward. Flagged, not
  repairable.
* **Zero-reach posts** are real posts, not errors; including them in the
  denominator would drag every rate toward zero. They are reported separately as
  a distribution-failure signal ({dq_counts['zero_reach_posts']} posts).
* **Viral posts are genuine**. They are labelled, not removed, because they drive
  the majority of reach (see insights summary) while being unusable for schedule
  optimisation.
* **Imputed counters** understate engagement by an unknown but small amount;
  affected posts are marked so any analysis can be re-run excluding them.
"""
    (REPORTS / "data_quality_report.md").write_text(report)

    print(f"export rows           : {rows_in}")
    print(f"after dedupe          : {dq_counts['posts_after_dedupe']}")
    print(f"analysed published    : {dq_counts['posts_published_analysed']}")
    print(f"quarantined           : {dq_counts['posts_quarantined']} {dq_counts['quarantine_reasons']}")
    print(f"viral flagged         : {dq_counts['viral_posts']}")
    print(f"zero-reach            : {dq_counts['zero_reach_posts']}")
    print(f"pooled ER (all)       : {kpis['headline']['pooled_er_pct']:.3f}%")
    print(f"pooled ER (ex-viral)  : {kpis['headline']['pooled_er_pct_ex_viral']:.3f}%")
    print(f"best day / hour       : {best_day} / {best_hour}")
    print(f"content top 3         : {[r['content_type'] for r in kpis['content_ranking'][:3]]}")
    print("star schema + reports written")


if __name__ == "__main__":
    main()

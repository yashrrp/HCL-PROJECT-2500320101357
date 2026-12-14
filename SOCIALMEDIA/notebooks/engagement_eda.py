# %% [markdown]
# # Social Media Engagement Analysis — Exploratory Notebook
#
# **Apex Arena Media** · 2025-01-01 → 2026-11-30 · 4,185 published posts
#
# This notebook is the analyst's working file: it reads the cleaned star-schema
# output, re-derives every headline KPI in front of you, and writes the charts
# that the dashboard and the PDF report display. It deliberately does **not**
# import the cleaning pipeline — if the numbers here disagreed with
# `scripts/clean_data.py`, that disagreement would be the finding.
#
# **Definitions used throughout**
#
# | KPI | Definition |
# |---|---|
# | Engagement | likes + comments + shares + saves |
# | Engagement rate (ER) | engagement ÷ views × 100, NULL when views = 0 |
# | Pooled ER | Σ engagement ÷ Σ views × 100 (never an average of post rates) |
# | Viral | robust z-score of log10(views) ≥ 3.5 using median/MAD |
# | Efficiency index | post ER ÷ platform median ER × 100 |
#
# Published to `notebooks/01_engagement_eda.ipynb` by `scripts/build_notebook.py`.

# %%
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import display

pd.set_option("display.width", 130)
pd.set_option("display.max_columns", 40)
pd.set_option("display.float_format", lambda v: f"{v:,.3f}")

DATA = Path("data/processed")
posts = pd.read_csv(DATA / "posts_clean.csv", parse_dates=["published_at"])
rejected = pd.read_csv(DATA / "rejected_posts.csv")
kpis = json.loads(Path("reports/kpi_metrics.json").read_text())

print(f"posts           : {len(posts):,}")
print(f"columns         : {len(posts.columns)}")
print(f"window          : {posts['published_at'].min():%Y-%m-%d} -> {posts['published_at'].max():%Y-%m-%d}")
print(f"quarantined rows: {len(rejected):,}")


# %% [markdown]
# ## 1. Data-quality gate
#
# The analysis may only start once the row arithmetic closes. The identity is:
# **raw export − duplicate rows = analysed + quarantined**.
#
# If this cell raises, everything downstream is untrustworthy.

# %%
reasons = (rejected.groupby("quarantine_reason").size()
           .sort_values(ascending=False).rename("rows").to_frame())
reasons["share_of_raw_%"] = reasons["rows"] / (len(posts) + len(rejected)) * 100
display(reasons)

raw_rows = len(posts) + len(rejected) + 12   # 12 duplicate rows were removed
assert raw_rows == kpis["data_quality"]["rows_in_export"], "raw row count drifted"
assert len(posts) + len(rejected) == kpis["data_quality"]["posts_after_dedupe"]
assert posts["post_id"].is_unique
print(f"\nraw {raw_rows:,} - 12 duplicates = {len(posts) + len(rejected):,} "
      f"= {len(posts):,} analysed + {len(rejected):,} quarantined  ✓")


# %% [markdown]
# ## 2. The engagement-rate formula
#
# Engagement rate is a per-post ratio. The two failure modes this guards against:
# a zero denominator (undefined, not 0%) and an engagement count above the reach
# that produced it (a measurement fault, quarantined upstream).
#
# Below: five posts recomputed from the raw counters, in full view.

# %%
def engagement_rate(likes, comments, shares, saves, views):
    """The one definition. Returns NaN when there is no audience base."""
    if views is None or views <= 0:
        return np.nan
    return (likes + comments + shares + saves) / views * 100


reach = posts[posts["views"] > 0]
sample = reach.sort_values("post_id").iloc[[120, 940, 1730, 2480, 3310]].copy()
sample["recomputed_er"] = [
    engagement_rate(r.likes, r.comments, r.shares, r.saves, r.views)
    for r in sample.itertuples()
]
sample["stored_er"] = sample["engagement_rate_pct"]
sample["diff"] = sample["recomputed_er"] - sample["stored_er"]
display(sample[["post_id", "platform", "views", "likes", "comments", "shares", "saves",
                "recomputed_er", "stored_er", "diff"]].reset_index(drop=True))
print(f"max absolute difference across the sample: {sample['diff'].abs().max():.10f} pp")


# %% [markdown]
# ## 3. Platform scorecard
#
# Pooled ER is weighted by audience, so a platform cannot win merely by posting
# more. Note the gap between pooled ER and median ER per platform: a wide gap
# means a handful of hits are carrying the average.

# %%
platform = (reach.groupby("platform")
            .agg(posts=("post_id", "size"), views=("views", "sum"),
                 engagements=("total_engagements", "sum"),
                 median_er=("engagement_rate_pct", "median")))
platform["pooled_er"] = platform["engagements"] / platform["views"] * 100
platform["reach_share_%"] = platform["views"] / platform["views"].sum() * 100
display(platform.sort_values("pooled_er", ascending=False))

fig, ax = plt.subplots(figsize=(7, 3))
order = platform.sort_values("pooled_er")["pooled_er"]
ax.barh(order.index, order.values, color="#3b82f6", height=0.55)
for i, (name, value) in enumerate(order.items()):
    ax.text(value + 0.15, i, f"{value:.2f}%", va="center", fontsize=9, weight="bold")
ax.set_xlim(0, order.max() * 1.2)
ax.set_xlabel("")
ax.set_xticks([])
ax.spines[["top", "right", "bottom"]].set_visible(False)
ax.set_title("Pooled engagement rate by platform", loc="left", weight="bold")
plt.tight_layout()
plt.show()


# %% [markdown]
# ## 4. Content performance
#
# Organic posts only (viral outliers are not a content strategy) and a floor of
# 40 posts per type, so a three-post series cannot top the chart.

# %%
organic = reach[reach["is_viral"] == 0]
content = (organic.groupby("content_type")
           .agg(posts=("post_id", "size"), views=("views", "sum"),
                engagements=("total_engagements", "sum"),
                median_er=("engagement_rate_pct", "median")))
content["pooled_er"] = content["engagements"] / content["views"] * 100
content = content[content["posts"] >= 40].sort_values("pooled_er", ascending=False)
content["eng_share_%"] = content["engagements"] / content["engagements"].sum() * 100
display(content)

spread = content["pooled_er"].max() - content["pooled_er"].min()
print(f"spread between best and worst content type: {spread:.2f} pp")

fig, ax = plt.subplots(figsize=(7, 3))
ax.barh(content.index[::-1], content["pooled_er"][::-1], color="#14b8a6", height=0.6)
for i, value in enumerate(content["pooled_er"][::-1]):
    ax.text(value + 0.15, i, f"{value:.2f}%", va="center", fontsize=9, weight="bold")
ax.set_xlim(0, content["pooled_er"].max() * 1.2)
ax.set_xticks([])
ax.spines[["top", "right", "bottom"]].set_visible(False)
ax.set_title("Organic pooled ER by content type", loc="left", weight="bold")
plt.tight_layout()
plt.show()


# %% [markdown]
# ## 5. Posting windows
#
# The grid is pooled ER per weekday × hour. Cells with fewer than five posts are
# blanked: a single post is not a schedule. Viral posts are excluded because no
# content lead can decide to go viral on a given Tuesday.

# %%
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = [9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21, 22, 23]
organic = organic.assign(dow=organic["published_at"].dt.strftime("%a"),
                         hour=organic["published_at"].dt.hour)

matrix = np.full((7, len(HOURS)), np.nan)
counts = np.zeros_like(matrix)
for r, day in enumerate(DOW):
    for c, hour in enumerate(HOURS):
        cell = organic[(organic["dow"] == day) & (organic["hour"] == hour)]
        counts[r, c] = len(cell)
        if len(cell) >= 5:
            matrix[r, c] = cell["total_engagements"].sum() / cell["views"].sum() * 100

fig, ax = plt.subplots(figsize=(10, 3.2))
im = ax.imshow(np.ma.masked_invalid(matrix), cmap="Blues", aspect="auto")
ax.set_xticks(range(len(HOURS)), [str(h) for h in HOURS])
ax.set_yticks(range(7), DOW)
ax.set_xlabel("hour of day")
for r in range(7):
    for c in range(len(HOURS)):
        if not np.isnan(matrix[r, c]):
            ax.text(c, r, f"{matrix[r, c]:.1f}", ha="center", va="center", fontsize=7,
                    color="white" if matrix[r, c] > np.nanpercentile(matrix, 70) else "#334155")
ax.set_title("Pooled ER: weekday × hour (organic, min 5 posts)", loc="left", weight="bold")
fig.colorbar(im, ax=ax, label="ER %", fraction=0.025)
plt.tight_layout()
plt.show()

def pooled_table(frame, key):
    agg = frame.groupby(key).agg(posts=("post_id", "size"), views=("views", "sum"),
                                 eng=("total_engagements", "sum"))
    agg["er"] = agg["eng"] / agg["views"] * 100
    return agg[["posts", "er"]]


by_day = pooled_table(organic, "dow").reindex(DOW)
by_hour = pooled_table(organic, "hour")
display(by_day)
best_day, worst_day = by_day["er"].idxmax(), by_day["er"].idxmin()
best_hour = by_hour[by_hour["posts"] >= 30]["er"].idxmax()
print(f"best day  : {best_day} ({by_day.loc[best_day, 'er']:.2f}%) vs {worst_day} "
      f"({by_day.loc[worst_day, 'er']:.2f}%) -> +{by_day['er'].max() - by_day['er'].min():.2f} pp")
print(f"best hour : {best_hour:02d}:00 ({by_hour.loc[best_hour, 'er']:.2f}%)")


# %% [markdown]
# ## 6. Viral outliers
#
# A mean/stdev fence is inflated by the outliers it is meant to find. Using the
# median and the median absolute deviation of log10(views) keeps the fence
# conservative — here it lands around 1.65M views.

# %%
logs = np.log10(reach["views"])
median = np.median(logs)
mad = np.median(np.abs(logs - median))
scale = 1.4826 * mad
fence = 10 ** (median + 3.5 * scale)
z = (logs - median) / scale
flagged = z >= 3.5

print(f"median log10(views) = {median:.4f}")
print(f"MAD                 = {mad:.4f}  (robust scale {scale:.4f})")
print(f"fence               = {fence:,.0f} views")
print(f"posts above fence   = {flagged.sum()} of {len(reach):,} ({flagged.mean()*100:.2f}%)")

cohort = reach.assign(is_viral=flagged.astype(int)).groupby("is_viral").agg(
    posts=("post_id", "size"), views=("views", "sum"),
    mean_views=("views", "mean"),
    pooled_er=("total_engagements", "sum"))
cohort["pooled_er_%"] = cohort["pooled_er"] / cohort["views"] * 100
cohort["reach_share_%"] = cohort["views"] / cohort["views"].sum() * 100
display(cohort[["posts", "views", "mean_views", "pooled_er_%", "reach_share_%"]])

viral = reach[flagged].sort_values("views", ascending=False)
display(viral[["post_id", "platform", "content_type", "views", "engagement_rate_pct"]]
        .reset_index(drop=True))

fig, ax = plt.subplots(figsize=(7, 3))
ax.hist(np.log10(reach["views"]), bins=60, color="#93b4f5", edgecolor="none")
ax.axvline(np.log10(fence), color="#b91c1c", linestyle="--", linewidth=1.6)
ax.text(np.log10(fence) + 0.05, ax.get_ylim()[1] * 0.85, f"viral fence\n{fence/1e6:.2f}M views",
        color="#b91c1c", fontsize=8)
ax.set_xlabel("log10(views)")
ax.set_ylabel("posts")
ax.spines[["top", "right"]].set_visible(False)
ax.set_title("Reach distribution and the robust viral fence", loc="left", weight="bold")
plt.tight_layout()
plt.show()


# %% [markdown]
# ## 7. Trend over time
#
# Rate, not volume. Total engagements rise with reach by construction, so a flat
# rate on growing reach still shows a rising bar chart — which is exactly how a
# weakening content mix hides.

# %%
monthly = organic.groupby(organic["published_at"].dt.strftime("%Y-%m")).agg(
    posts=("post_id", "size"), views=("views", "sum"),
    engagements=("total_engagements", "sum"))
monthly["pooled_er"] = monthly["engagements"] / monthly["views"] * 100
display(monthly.head(3))
display(monthly.tail(3))
print(f"first month ER {monthly['pooled_er'].iloc[0]:.2f}% -> last "
      f"{monthly['pooled_er'].iloc[-1]:.2f}% ({monthly['pooled_er'].iloc[-1] - monthly['pooled_er'].iloc[0]:+.2f} pp)")
print(f"peak {monthly['pooled_er'].max():.2f}% ({monthly['pooled_er'].idxmax()}), "
      f"trough {monthly['pooled_er'].min():.2f}% ({monthly['pooled_er'].idxmin()})")

fig, ax = plt.subplots(figsize=(9, 3))
ax.plot(monthly.index, monthly["pooled_er"], marker="o", markersize=3.5,
        color="#2563eb", linewidth=2)
ax.fill_between(monthly.index, monthly["pooled_er"], monthly["pooled_er"].min() - 0.6,
                color="#2563eb", alpha=0.10)
ax.set_ylim(monthly["pooled_er"].min() - 0.6, monthly["pooled_er"].max() + 0.4)
ax.set_ylabel("pooled ER %")
ax.tick_params(axis="x", rotation=45, labelsize=7)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#eef2f7")
ax.set_title("Pooled engagement rate by month (organic)", loc="left", weight="bold")
plt.tight_layout()
plt.show()


# %% [markdown]
# ## 8. Campaign performance vs the always-on baseline
#
# A campaign that adds posts but not engagement rate is buying volume, not
# resonance. Lift is measured against `Always-On`, the same denominator.

# %%
campaign = organic.groupby("campaign").agg(
    posts=("post_id", "size"), views=("views", "sum"),
    engagements=("total_engagements", "sum"))
campaign["pooled_er"] = campaign["engagements"] / campaign["views"] * 100
baseline = campaign.loc["Always-On", "pooled_er"]
campaign["lift_vs_baseline_%"] = (campaign["pooled_er"] / baseline - 1) * 100
display(campaign.sort_values("pooled_er", ascending=False))


# %% [markdown]
# ## 9. What this notebook does not prove
#
# 1. **No causal design.** The Sunday/21:00 effect is an association, confounded
#    by match calendar and content mix. The test is a four-week experiment.
# 2. **Survivorship bias.** 26 posts were deleted before analysis; if the weakest
#    were removed, published ER is overstated.
# 3. **Platform views are not equivalent.** Compare within a platform, or use the
#    efficiency index, not raw ER across platforms.
# 4. **ER is not revenue.** A low-ER match preview may still drive ticket clicks;
#    no conversion data exists in this export.
#
# ## 10. Reproduce and verify
#
# ```bash
# .venv/bin/python scripts/run_all.sh          # regenerate data + reports
# .venv/bin/python scripts/verify_kpis.py      # 22 independent checks
# .venv/bin/python scripts/build_report_pdf.py # the 9-page PDF pack
# .venv/bin/python scripts/build_demo_video.py # the captioned walkthrough
# ```
#
# Rebuilt notebook: `scripts/build_notebook.py` (executes this source).

# %%
summary = {
    "posts_analysed": int(len(posts)),
    "pooled_er_pct": round(reach["total_engagements"].sum() / reach["views"].sum() * 100, 4),
    "organic_er_pct": round(organic["total_engagements"].sum() / organic["views"].sum() * 100, 4),
    "best_day": best_day,
    "best_hour": f"{best_hour:02d}:00",
    "top_content": content.index[0],
    "viral_posts": int(flagged.sum()),
}
print(json.dumps(summary, indent=2))
assert summary["best_day"] == kpis["best_posting_day"]
assert summary["best_hour"] == kpis["best_posting_hour"]
assert summary["top_content"] == kpis["content_ranking"][0]["content_type"]
print("\nnotebook agrees with reports/kpi_metrics.json ✓")

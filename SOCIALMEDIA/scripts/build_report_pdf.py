#!/usr/bin/env python3
"""
Build the printable dashboard pack: reports/Apex_Media_Engagement_Report.pdf

Nine A4-landscape pages that carry the same numbers as the interactive dashboard
and the insights summary, so the project can be reviewed without a browser, Power
BI or Oracle. Everything is derived from data/processed + reports/kpi_metrics.json.

Run:  .venv/bin/python scripts/build_report_pdf.py [--png]
      --png also writes page images to .tmp/pages for layout review
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _viz as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
OUT = REPORTS / "Apex_Media_Engagement_Report.pdf"
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = [9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21, 22, 23]
TOTAL_PAGES = 9


def load():
    posts = pd.read_csv(PROCESSED / "posts_clean.csv")
    rejected = pd.read_csv(PROCESSED / "rejected_posts.csv")
    kpis = json.loads((REPORTS / "kpi_metrics.json").read_text())
    posts["published_at"] = pd.to_datetime(posts["published_at"])
    return posts, rejected, kpis


def pooled(frame: pd.DataFrame) -> float:
    v = frame["views"].sum()
    return float(frame["total_engagements"].sum() / v * 100) if v else float("nan")


# --------------------------------------------------------------------------- #
def page_cover(pdf, posts, kpis):
    fig = V.new_page()
    fig.patches.append(
        plt.Rectangle((0, 0.62), 1, 0.38, facecolor=V.NAVY, edgecolor="none", transform=fig.transFigure)
    )
    fig.add_artist(plt.Rectangle((0, 0.612), 1, 0.008, facecolor=V.AMBER, edgecolor="none",
                                 transform=fig.transFigure))

    fig.text(0.06, 0.905, "APEX ARENA MEDIA", fontsize=9.5, color="#a9bfe0", weight="bold")
    fig.text(0.06, 0.815, "Social Media Engagement Analysis", fontsize=30, color="white", weight="bold")
    fig.text(0.06, 0.765, "Four platforms · 23 months · 4,185 posts · one governed definition of engagement",
             fontsize=11.5, color="#c7d7ef")
    fig.text(0.06, 0.705, "Data Analyst project 24 — Sports and entertainment", fontsize=9,
             color="#8fa9cd")
    fig.text(0.06, 0.665, f"Analysis window  2025-01-01 → 2026-11-30", fontsize=9, color="#8fa9cd")

    head = kpis["headline"]
    stats = [
        ("Pooled engagement rate", f"{head['pooled_er_pct']:.2f}%", "engagements ÷ views"),
        ("Organic engagement rate", f"{head['pooled_er_pct_ex_viral']:.2f}%", "viral outliers excluded"),
        ("Posts analysed", V.fmt_int(head["posts_analysed"]), "of 4,269 raw rows"),
        ("Reach analysed", V.fmt_compact(head["total_views"]), "views across 4 platforms"),
    ]
    width = (0.945 - 0.055 - 3 * 0.018) / 4
    for i, (k, v, n) in enumerate(stats):
        x = 0.055 + i * (width + 0.018)
        V.card(fig, x, 0.225, width, 0.30, V.ACCENT if i != 1 else V.TEAL)
        fig.text(x + 0.022, 0.455, k.upper(), fontsize=7.4, color=V.MUTED, weight="bold")
        fig.text(x + 0.022, 0.335, v, fontsize=27, color=V.INK, weight="bold")
        fig.text(x + 0.022, 0.265, n, fontsize=8, color=V.MUTED)

    fig.text(0.055, 0.16, "CONTENTS", fontsize=7.8, color=V.MUTED, weight="bold")
    contents = [
        "2  Executive summary",
        "3  Engagement trend",
        "4  Platform scorecard",
        "5  Content performance",
        "6  Posting windows",
        "7  Viral cohort",
        "8  Data quality",
        "9  Method, definitions, limits",
    ]
    for i, item in enumerate(contents):
        col, row = divmod(i, 4)
        fig.text(0.055 + col * 0.30, 0.125 - row * 0.032, item, fontsize=8.8, color=V.SOFT)

    fig.text(0.945, 0.10, f"Generated {dt.date.today().isoformat()}", fontsize=8, color=V.MUTED, ha="right")
    fig.text(0.945, 0.072, "Reproducible: scripts/build_report_pdf.py", fontsize=8, color=V.MUTED, ha="right")
    return fig


def page_summary(pdf, posts, kpis):
    fig = V.new_page()
    head = kpis["headline"]
    V.page_header(fig, "02 · Executive summary", "Engagement is flat; composition is the story",
                  "23 months of publishing produced a 0.43 pp improvement — inside the noise. What changed is the mix.")
    V.kpi_cards(fig, [
        {"k": "Pooled ER", "v": f"{head['pooled_er_pct']:.2f}%", "n": "Σ engagements ÷ Σ views", "accent": V.ACCENT},
        {"k": "Median ER", "v": f"{head['median_er_pct_ex_viral']:.2f}%", "n": "typical organic post", "accent": V.ACCENT},
        {"k": "Viral reach", "v": f"{head['viral_share_of_views_pct']:.1f}%", "n": "from 10 of 4,185 posts", "accent": V.AMBER},
        {"k": "Best day", "v": "Sunday", "n": "10.28% vs Mon 8.50%", "accent": V.TEAL},
        {"k": "Best hour", "v": "21:00", "n": "9.95% vs 10:00 8.12%", "accent": V.TEAL},
        {"k": "Follower conv.", "v": f"{head['follower_conversion_pct']:.3f}%", "n": "301,038 followers", "accent": V.ACCENT},
    ], y=0.655, height=0.13, label_size=6.5, value_size=17.0, note_size=6.7)

    findings = [
        ("Timing is a small lever.", "Sunday beats Monday by 1.78 pp (+21%) and 21:00 beats 10:00 by 1.83 pp. Real, but bounded."),
        ("Content type is the big lever.", "Meme & Reaction earns 13.83% organic ER against Match Preview's 6.00% — a 7.83 pp spread, 4× the weekday effect."),
        ("Effort and return are inverted on X.", "836 posts (20% of volume) for 2.9% of reach and 0.9% of engagements, at 3.08% ER."),
        ("Reach is extremely concentrated.", "10 posts carry 14.15% of all views; the average viral post reached 68× the average organic post."),
        ("Campaign volume ≠ campaign performance.", "Playoffs lifted ER 9.5% above baseline; Season Launch ran 6.6% below it on 742 posts."),
    ]
    fig.text(0.055, 0.592, "WHAT THE DATA SAYS", fontsize=7.8, color=V.MUTED, weight="bold")
    y = 0.548
    for i, (headline, detail) in enumerate(findings, 1):
        fig.text(0.055, y, f"{i}", fontsize=16, color="#cbd5e1", weight="bold")
        fig.text(0.09, y + 0.011, headline, fontsize=9.8, color=V.INK, weight="bold")
        fig.text(0.09, y - 0.013, textwrap.fill(detail, 112), fontsize=8.3, color=V.SOFT)
        y -= 0.083

    V.note_block(
        fig, 0.055, 0.068, 0.89, 0.10, "Read this before quoting a number",
        "Rates are ratios of sums (Σ engagements ÷ Σ views), never averages of post rates. "
        "Zero-view posts are kept but never enter a denominator. Viral posts are flagged by a "
        "robust z-score (median/MAD of log10 views, fence ≈1.65M) and excluded from schedule analysis only.",
        V.AMBER,
    )
    V.page_footer(fig, 2, TOTAL_PAGES)
    return fig


def page_trend(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "03 · Trend", "Engagement rate is flat over 23 months",
                  "Pooled ER by month, viral posts excluded. The dip is a mix problem, not a reach problem.")

    monthly = pd.DataFrame(kpis["monthly"])
    months = monthly["year_month"].tolist()
    er = monthly["pooled_er_pct"].astype(float).tolist()
    views = monthly["views"].astype(float).tolist()

    ax = fig.add_axes([0.075, 0.42, 0.585, 0.33])
    V.line_with_area(ax, range(len(er)), er, V.ACCENT, "Pooled ER (%)")
    ax.set_xticks(range(0, len(months), 2))
    ax.set_xticklabels([months[i] for i in range(0, len(months), 2)], rotation=0, fontsize=7.4)
    ax.set_ylim(min(er) - 0.5, max(er) + 0.5)
    hi_i, lo_i = int(np.argmax(er)), int(np.argmin(er))
    for idx, colour, label in ((hi_i, V.GREEN, "peak"), (lo_i, V.RED, "trough")):
        ax.scatter([idx], [er[idx]], s=42, color=colour, zorder=5)
        ax.annotate(f"{months[idx]}  {er[idx]:.2f}%", (idx, er[idx]),
                    textcoords="offset points", xytext=(0, 12 if idx != hi_i else 12),
                    ha="center", fontsize=7.8, color=colour, weight="bold")
    ax.plot([len(er) - 1], [er[-1]], marker="o", color=V.ACCENT, markersize=5, zorder=6)
    ax.annotate(f"{months[-1]}  {er[-1]:.2f}%", (len(er) - 1, er[-1]), textcoords="offset points",
                xytext=(0, -18), ha="center", fontsize=7.8, color=V.ACCENT, weight="bold")

    ax2 = fig.add_axes([0.075, 0.19, 0.585, 0.16])
    ax2.bar(range(len(views)), [v / 1e6 for v in views], color="#c7d7ef", edgecolor="none")
    ax2.set_ylabel("Views (M)", fontsize=7.6, labelpad=4)
    ax2.set_xticks(range(0, len(months), 2))
    ax2.set_xticklabels([months[i] for i in range(0, len(months), 2)], fontsize=7.2)
    V.style_axes(ax2, grid_axis="y")
    ax2.tick_params(axis="x", length=0)

    fig.text(0.70, 0.735, "THE ARITHMETIC", fontsize=7.6, color=V.MUTED, weight="bold")
    rows = [
        ("First month 2025-01", f"{er[0]:.2f}%"),
        ("Last month 2026-11", f"{er[-1]:.2f}%"),
        ("Change", f"+{er[-1] - er[0]:.2f} pp"),
        ("Peak", f"{max(er):.2f}% ({months[hi_i]})"),
        ("Trough", f"{min(er):.2f}% ({months[lo_i]})"),
        ("Worst QoQ (2025 Q2→Q3)", "−1.31 pp"),
    ]
    y = 0.70
    for label, value in rows:
        fig.text(0.70, y, label, fontsize=7.9, color=V.MUTED)
        fig.text(0.945, y, value, fontsize=8.2, color=V.INK, weight="bold", ha="right")
        y -= 0.040

    V.note_block(fig, 0.70, 0.20, 0.245, 0.24, "Why this matters",
                 "Engagement volume grew because reach grew. Rate did not. Set next quarter's target on ER, and review the 2025 Q3 dip against that quarter's content mix.",
                 V.AMBER)
    V.page_footer(fig, 3, TOTAL_PAGES)
    return fig


def page_platform(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "04 · Platform scorecard", "TikTok carries the reach; X costs effort it never returns",
                  "Pooled engagement rate by platform, viral outliers excluded. Shares are of all analysed reach.")

    reach = posts[posts["views"] > 0]
    ranking = pd.DataFrame(kpis["platform_ranking"]).sort_values("pooled_er_pct", ascending=False)
    total_views = reach["views"].sum()
    ax = fig.add_axes([0.085, 0.47, 0.39, 0.28])
    V.barh(ax, ranking["platform"].tolist(), ranking["pooled_er_pct"].tolist(), V.ACCENT,
           label_size=9.2)
    ax.set_title("Pooled ER by platform", loc="left", pad=12)

    ax2 = fig.add_axes([0.565, 0.47, 0.38, 0.28])
    views_by = [reach[reach["platform"] == p]["views"].sum() / 1e6 for p in ranking["platform"]]
    ax2.barh(np.arange(len(ranking))[::-1], views_by, height=0.56, color="#93b4f5", edgecolor="none")
    for yy, v in zip(np.arange(len(ranking))[::-1], views_by):
        ax2.text(v + max(views_by) * 0.015, yy, f"{v:.1f}M", va="center", fontsize=8.4, color=V.INK)
    ax2.set_yticks(np.arange(len(ranking))[::-1])
    ax2.set_yticklabels(ranking["platform"].tolist(), fontsize=9.2)
    ax2.set_xlim(0, max(views_by) * 1.22)
    ax2.set_xticks([])
    V.style_axes(ax2, grid_axis="x", hide_y=True)
    ax2.spines["bottom"].set_visible(False)
    ax2.tick_params(axis="x", length=0)
    ax2.set_title("Views (millions)", loc="left", pad=12)

    rows = []
    for _, r in ranking.iterrows():
        sub = reach[reach["platform"] == r["platform"]]
        rows.append([
            r["platform"], V.fmt_int(r["posts"]), V.fmt_compact(r["views"]),
            f"{r['views'] / total_views * 100:.1f}%",
            f"{r['pooled_er_pct']:.2f}%", f"{r['median_er']:.2f}%",
            f"{sub['shares'].sum() / sub['views'].sum() * 100:.2f}%",
            f"{sub['new_followers'].sum() / sub['views'].sum() * 100:.3f}%",
        ])
    tax = fig.add_axes([0.075, 0.13, 0.87, 0.24])
    V.data_table(tax, ["Platform", "Posts", "Views", "Reach share", "Pooled ER", "Median ER",
                       "Amplification", "Follower conv."], rows,
                 [0.17, 0.09, 0.11, 0.12, 0.12, 0.12, 0.13, 0.14], fontsize=8.4,
                 align=["left"] + ["right"] * 7, row_height=0.16)
    V.page_footer(fig, 4, TOTAL_PAGES)
    return fig


def page_content(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "05 · Content performance", "Content type moves engagement four times more than timing",
                  "Organic posts only, minimum 40 posts per type. Meme & Reaction leads; Match Preview trails.")

    ranking = pd.DataFrame(kpis["content_ranking"]).sort_values("pooled_er_pct", ascending=False)
    ax = fig.add_axes([0.185, 0.44, 0.345, 0.31])
    V.barh(ax, ranking["content_type"].tolist(), ranking["pooled_er_pct"].tolist(), V.TEAL,
           label_size=8.8)
    ax.set_title("Organic pooled ER by content type", loc="left", pad=12)

    organic = posts[(posts["views"] > 0) & (posts["is_viral"] == 0)]
    share = (organic.groupby("content_type")["total_engagements"].sum()
             / organic["total_engagements"].sum() * 100)
    ax2 = fig.add_axes([0.615, 0.44, 0.325, 0.31])
    ordered_share = [share.get(c, 0) for c in ranking["content_type"]]
    ax2.barh(np.arange(len(ranking))[::-1], ordered_share, height=0.56, color="#99d5cb", edgecolor="none")
    for yy, v in zip(np.arange(len(ranking))[::-1], ordered_share):
        ax2.text(v + 0.25, yy, f"{v:.1f}%", va="center", fontsize=8.2, color=V.INK)
    ax2.set_yticks(np.arange(len(ranking))[::-1])
    ax2.set_yticklabels([])
    ax2.set_xlim(0, max(ordered_share) * 1.28)
    ax2.set_xticks([])
    V.style_axes(ax2, grid_axis="x", hide_y=True)
    ax2.spines["bottom"].set_visible(False)
    ax2.tick_params(axis="x", length=0)
    ax2.set_title("Share of all organic engagement", loc="left", pad=12)

    rows = []
    for _, r in ranking.iterrows():
        rows.append([r["content_type"], V.fmt_int(r["posts"]), V.fmt_compact(r["views"]),
                     f"{r['pooled_er_pct']:.2f}%", f"{r['median_er']:.2f}%",
                     f"{share.get(r['content_type'], 0):.1f}%"])
    tax = fig.add_axes([0.075, 0.14, 0.60, 0.22])
    V.data_table(tax, ["Content type", "Posts", "Views", "Pooled ER", "Median ER", "Eng. share"],
                 rows, [0.26, 0.11, 0.13, 0.13, 0.13, 0.13], fontsize=8.4,
                 align=["left"] + ["right"] * 5, row_height=0.14)

    V.note_block(fig, 0.70, 0.14, 0.245, 0.20, "The reallocation case",
                 "Previews are the second most-produced type and the least engaging. Shifting ~15% of preview volume to memes and polls is the cheapest engagement win in the data — subject to the conversion caveat on page 9.",
                 V.AMBER)
    V.page_footer(fig, 5, TOTAL_PAGES)
    return fig


def page_schedule(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "06 · Posting windows", "Sunday evening is the best slot",
                  "Pooled ER by weekday × hour, organic posts only, cells need at least 5 posts. Sunday beats Monday by 1.78 pp (+21%). Viral posts are excluded by design.")

    organic = posts[(posts["views"] > 0) & (posts["is_viral"] == 0)].copy()
    organic["dow"] = organic["published_at"].dt.strftime("%a")
    organic["hour"] = organic["published_at"].dt.hour

    matrix = np.full((7, len(HOURS)), np.nan)
    for ri, day in enumerate(DOW):
        for ci, hour in enumerate(HOURS):
            cell = organic[(organic["dow"] == day) & (organic["hour"] == hour)]
            if len(cell) >= 5:
                matrix[ri, ci] = pooled(cell)

    ax = fig.add_axes([0.085, 0.42, 0.50, 0.34])
    V.heatmap(ax, matrix, DOW, [str(h) for h in HOURS])
    ax.set_title("Pooled ER (%) — weekday × hour", loc="left", pad=12)
    ax.set_xlabel("Hour of day", fontsize=7.6, labelpad=6)

    dow = pd.DataFrame(kpis["dow_ranking"]).set_index("day_abbr").reindex(DOW).reset_index()
    ax2 = fig.add_axes([0.085, 0.14, 0.24, 0.19])
    ax2.bar(range(7), dow["pooled_er_pct"], color=["#93b4f5"] * 6 + [V.TEAL], edgecolor="none")
    for i, v in enumerate(dow["pooled_er_pct"]):
        ax2.text(i, v + 0.08, f"{v:.1f}", ha="center", fontsize=7.0, color=V.INK)
    ax2.set_xticks(range(7))
    ax2.set_xticklabels(DOW, fontsize=7.4)
    ax2.set_ylim(min(dow["pooled_er_pct"]) - 0.6, max(dow["pooled_er_pct"]) + 0.7)
    ax2.set_yticks([])
    V.style_axes(ax2, grid_axis="", hide_y=True)
    ax2.set_title("By weekday (%)", loc="left", fontsize=9)
    ax2.spines["bottom"].set_visible(False)

    hours = pd.DataFrame(kpis["hour_ranking"]).sort_values("hour_label")
    ax3 = fig.add_axes([0.36, 0.14, 0.225, 0.19])
    top_hours = hours.sort_values("pooled_er_pct", ascending=False)["hour_label"].tolist()
    ax3.bar(range(len(hours)), hours["pooled_er_pct"], color="#93b4f5", edgecolor="none")
    for i, (lab, v) in enumerate(zip(hours["hour_label"], hours["pooled_er_pct"])):
        if lab in top_hours[:2]:
            ax3.patches[i].set_color(V.TEAL)
    ax3.set_xticks(range(len(hours)))
    ax3.set_xticklabels([h.replace(":00", "") for h in hours["hour_label"]], fontsize=6.4)
    ax3.set_yticks([])
    ax3.set_ylim(min(hours["pooled_er_pct"]) - 0.6, max(hours["pooled_er_pct"]) + 0.7)
    V.style_axes(ax3, grid_axis="", hide_y=True)
    ax3.set_title("By hour (%)", loc="left", fontsize=9)
    ax3.spines["bottom"].set_visible(False)

    fig.text(0.62, 0.72, "THE UPLIFT", fontsize=7.6, color=V.MUTED, weight="bold")
    morning = organic[organic["hour"].between(9, 11)]
    evening = organic[organic["hour"].between(19, 22)]
    rows = [
        ("Sunday", f"{dow['pooled_er_pct'].max():.2f}%"),
        ("Monday", f"{dow['pooled_er_pct'].min():.2f}%"),
        ("Sunday vs Monday", f"+{dow['pooled_er_pct'].max() - dow['pooled_er_pct'].min():.2f} pp"),
        ("Weekend vs weekday", f"{pooled(organic[organic['is_weekend'] == 1]):.2f}% vs {pooled(organic[organic['is_weekend'] == 0]):.2f}%"),
        ("Evening 19-22", f"{pooled(evening):.2f}%"),
        ("Morning 09-11", f"{pooled(morning):.2f}%"),
        ("21:00 vs 10:00", "+1.83 pp"),
    ]
    y = 0.68
    for label, value in rows:
        fig.text(0.62, y, label, fontsize=8.2, color=V.MUTED)
        fig.text(0.945, y, value, fontsize=8.6, color=V.INK, weight="bold", ha="right")
        y -= 0.043

    V.note_block(fig, 0.62, 0.14, 0.325, 0.20, "Association, not proof",
                 "The weekend effect is confounded with match days and content mix: more highlights and memes run at weekends. The heatmap does not control for content type. The defensible test is a four-week experiment holding content constant across two slots.",
                 V.AMBER)
    V.page_footer(fig, 6, TOTAL_PAGES)
    return fig


def page_viral(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "07 · Viral cohort", "Ten posts carry 14% of all reach — and they engage harder too",
                  "Viral = robust z-score of log10(views) ≥ 3.5 (median/MAD), which puts the fence at ≈1.65M views.")

    reach = posts[posts["views"] > 0]
    viral = reach[reach["is_viral"] == 1].sort_values("views", ascending=False)
    organic = reach[reach["is_viral"] == 0]
    total = reach["views"].sum()

    rows = []
    for _, r in viral.iterrows():
        rows.append([r["post_id"], r["platform"], r["content_type"], V.fmt_int(r["views"]),
                     f"{r['engagement_rate_pct']:.2f}%"])
    tax = fig.add_axes([0.07, 0.40, 0.47, 0.35])
    V.data_table(tax, ["Post", "Platform", "Type", "Views", "ER"], rows,
                 [0.20, 0.20, 0.36, 0.20, 0.16], fontsize=8.2,
                 align=["left", "left", "left", "right", "right"], row_height=0.145)
    fig.text(0.07, 0.755, "THE TEN FLAGGED POSTS", fontsize=7.6, color=V.MUTED, weight="bold")

    ax = fig.add_axes([0.60, 0.585, 0.345, 0.15])
    labels = ["Viral\n(10 posts)", "Organic\n(4,150 posts)"]
    vals = [viral["views"].mean() / 1e6, organic["views"].mean() / 1e6]
    ax.bar(labels, vals, color=[V.AMBER, "#93b4f5"], width=0.5, edgecolor="none")
    for i, v in enumerate(vals):
        ax.text(i, v + 0.12, f"{v:.2f}M", ha="center", fontsize=11, color=V.INK, weight="bold")
    ax.set_ylabel("Average views per post (M)", fontsize=7.6)
    ax.set_yticks([])
    V.style_axes(ax, grid_axis="", hide_y=True)
    ax.spines["bottom"].set_visible(False)
    fig.text(0.60, 0.778, "68× reach per post", fontsize=10.5, color=V.INK, weight="bold")

    organic_er = pooled(organic)
    viral_er = pooled(viral)
    fig.text(0.60, 0.505, "COHORT COMPARISON", fontsize=7.6, color=V.MUTED, weight="bold")
    compare = [
        ("Viral reach share", f"{viral['views'].sum() / total * 100:.2f}%"),
        ("Viral posts", f"{len(viral)} of {len(reach):,} with reach"),
        ("Viral pooled ER", f"{viral_er:.2f}%"),
        ("Organic pooled ER", f"{organic_er:.2f}%"),
        ("Headline ER with viral", f"{kpis['headline']['pooled_er_pct']:.2f}%"),
        ("Headline ER without", f"{kpis['headline']['pooled_er_pct_ex_viral']:.2f}%"),
    ]
    y = 0.472
    for label, value in compare:
        fig.text(0.60, y, label, fontsize=7.9, color=V.MUTED)
        fig.text(0.945, y, value, fontsize=8.2, color=V.INK, weight="bold", ha="right")
        y -= 0.038

    V.note_block(fig, 0.07, 0.09, 0.87, 0.10, "Method note",
                 "A mean/stdev fence would have been dragged upward by these same ten posts and flagged almost nothing. Median/MAD keeps the fence conservative, which is why 8–15× hits stay organic and only the extreme tail is labelled.",
                 V.AMBER)
    V.page_footer(fig, 7, TOTAL_PAGES)
    return fig


def page_data_quality(pdf, posts, rejected, kpis):
    fig = V.new_page()
    dq = kpis["data_quality"]
    V.page_header(fig, "08 · Data quality", "1.7% of the export could not be trusted — and that is now visible",
                  "Every rejected row is in the register with a reason. Nothing was silently dropped.")

    reasons = dq["quarantine_reasons"]
    issue_rows = [
        ["Duplicate post_id rows", f"{reasons.get('duplicate_post_id_rows_removed', 0)}", "De-duplicated, most complete export kept"],
        ["Deleted / removed posts", f"{reasons.get('deleted_post', 0)}", "Quarantined — content no longer exists"],
        ["Negative counters", f"{reasons.get('negative_counter', 0)}", "Quarantined — true value not inferable"],
        ["Engagement > views", f"{reasons.get('engagement_exceeds_views', 0)}", "Quarantined — measurement fault"],
        ["Missing views", f"{reasons.get('missing_views', 0)}", "Quarantined — no denominator"],
        ["Unparseable timestamps", f"{reasons.get('invalid_timestamp', 0)}", "Quarantined — never guessed"],
        ["Outside analysis window", f"{reasons.get('outside_analysis_window', 0)}", "Quarantined"],
        ["Zero-view posts", f"{dq['zero_reach_posts']}", "Kept and flagged, excluded from rates"],
        ["Label variants fixed", f"{dq['platform_label_variants_fixed'] + dq['content_label_variants_fixed']}", "Canonicalised, not dropped"],
        ["Counters imputed as zero", f"{dq['posts_with_imputed_counters']}", "Flagged per post"],
    ]
    tax = fig.add_axes([0.07, 0.33, 0.55, 0.42])
    V.data_table(tax, ["Issue", "Rows", "Handling rule"], issue_rows,
                 [0.40, 0.12, 0.68], fontsize=8.0, align=["left", "right", "left"],
                 row_height=0.115)
    fig.text(0.07, 0.755, "ISSUE INVENTORY", fontsize=7.6, color=V.MUTED, weight="bold")

    # Two headline counts instead of a two-bar chart: with 72 against 4,185 the
    # bars are unreadable and the labels collide, while the numbers are the point.
    card_w = 0.132
    V.card(fig, 0.655, 0.60, card_w, 0.14, V.ACCENT)
    fig.text(0.668, 0.705, "ANALYSED", fontsize=6.8, color=V.MUTED, weight="bold")
    fig.text(0.668, 0.645, V.fmt_int(dq["posts_published_analysed"]), fontsize=19, color=V.INK, weight="bold")
    fig.text(0.668, 0.612, "published posts", fontsize=6.8, color=V.MUTED)

    V.card(fig, 0.802, 0.60, card_w, 0.14, V.RED)
    fig.text(0.815, 0.705, "QUARANTINED", fontsize=6.8, color=V.MUTED, weight="bold")
    fig.text(0.815, 0.645, V.fmt_int(dq["posts_quarantined"]), fontsize=19, color=V.INK, weight="bold")
    fig.text(0.815, 0.612, f"{dq['posts_quarantined'] / dq['rows_in_export'] * 100:.1f}% of the export", fontsize=6.8, color=V.MUTED)

    fig.text(0.655, 0.552, "THE IDENTITY", fontsize=7.6, color=V.MUTED, weight="bold")
    lines = [
        ("Raw export rows", V.fmt_int(dq["rows_in_export"])),
        ("− duplicate rows", V.fmt_int(reasons.get("duplicate_post_id_rows_removed", 0))),
        ("= distinct posts", V.fmt_int(dq["posts_after_dedupe"])),
        ("= analysed + quarantined", f"{V.fmt_int(dq['posts_published_analysed'])} + {V.fmt_int(dq['posts_quarantined'])}"),
    ]
    y = 0.518
    for label, value in lines:
        fig.text(0.655, y, label, fontsize=7.8, color=V.SOFT)
        fig.text(0.945, y, value, fontsize=7.8, color=V.INK, weight="bold", ha="right")
        y -= 0.034

    V.note_block(fig, 0.655, 0.20, 0.29, 0.15, "Zero-reach signal",
                 "25 published posts got no views at all: Instagram 10, YouTube 6, X 6, TikTok 3. A distribution failure, not a content failure — hand it to the publishing team monthly.",
                 V.AMBER)
    V.page_footer(fig, 8, TOTAL_PAGES)
    return fig


def page_method(pdf, posts, kpis):
    fig = V.new_page()
    V.page_header(fig, "09 · Method", "One definition, three implementations, 22 checks",
                  "Why the numbers can be trusted, and what they cannot tell you.")

    rows = [
        ["Engagement", "likes + comments + shares + saves", "Link clicks excluded: traffic, not engagement"],
        ["Engagement rate", "engagement ÷ views × 100", "NULL when views = 0; capped at 100%"],
        ["Pooled ER", "Σ engagement ÷ Σ views × 100", "Used for every ranking"],
        ["Median post ER", "median of per-post ER", "Skew check, shown beside pooled"],
        ["Viral post", "robust z of log10(views) ≥ 3.5", "Median/MAD; fence ≈1.65M views"],
        ["Efficiency index", "post ER ÷ platform median ER × 100", "100 = typical for its platform"],
        ["Best day / hour", "highest pooled ER, organic", "min 50 / 30 posts; viral excluded"],
    ]
    tax = fig.add_axes([0.07, 0.47, 0.55, 0.29])
    V.data_table(tax, ["KPI", "Definition", "Rule"], rows, [0.19, 0.34, 0.40], fontsize=7.4,
                 row_height=0.135)
    fig.text(0.07, 0.755, "DEFINITIONS", fontsize=7.6, color=V.MUTED, weight="bold")

    checks = [
        ["A", "ER recomputed on 10 posts", "max diff 0.00000000 pp"],
        ["B", "Best day / hour re-derived", "Sun / 21:00 confirmed"],
        ["C", "Top-3 content types agree", "Meme, Poll, Highlight"],
        ["D", "Row reconciliation", "4,269 − 12 = 4,185 + 72"],
        ["E", "Zero / deleted / viral handled", "25 / 26 / 10"],
        ["F", "Invariants", "ER 0–100, no orphans, no negatives"],
        ["G", "SQL ↔ Python parity", "max delta 0.000038 pp"],
    ]
    tax2 = fig.add_axes([0.07, 0.14, 0.55, 0.27])
    V.data_table(tax2, ["Group", "Check", "Evidence"], checks, [0.09, 0.36, 0.44], fontsize=7.9,
                 row_height=0.115)
    fig.text(0.07, 0.44, "VERIFICATION (22/22 PASSING)", fontsize=7.6, color=V.MUTED, weight="bold")

    fig.text(0.66, 0.755, "WHAT WOULD CHANGE THIS", fontsize=7.6, color=V.MUTED, weight="bold")
    limits = [
        ("No causal design.", "Associations only; the Sunday/21:00 effect is confounded by match calendar and content mix."),
        ("Survivorship bias.", "26 posts were deleted; if the weakest were removed, published ER is overstated."),
        ("Views are self-reported.", "A view is not defined identically across platforms; compare within platform."),
        ("One brand, 23 months.", "Season and year effects cannot be separated with fewer than two full cycles."),
        ("ER is not revenue.", "Previews may drive ticket clicks with low ER; no conversion data exists here."),
    ]
    y = 0.715
    for head, body in limits:
        fig.text(0.66, y, head, fontsize=8.8, color=V.INK, weight="bold")
        fig.text(0.66, y - 0.032, textwrap.fill(body, 50), fontsize=7.6, color=V.SOFT, linespacing=1.45)
        y -= 0.089

    V.note_block(fig, 0.66, 0.075, 0.28, 0.155, "Scope",
                 "Batch snapshot, post level, 2025-01-01 → 2026-11-30. Excludes paid spend, comment sentiment, attribution to ticket or subscription revenue, and real-time ingestion.",
                 V.AMBER)
    V.page_footer(fig, 9, TOTAL_PAGES)
    return fig


def main() -> int:
    posts, rejected, kpis = load()
    REPORTS.mkdir(exist_ok=True)
    dump_png = "--png" in sys.argv
    png_dir = ROOT / ".tmp" / "pages"
    if dump_png:
        png_dir.mkdir(parents=True, exist_ok=True)

    pages = [
        ("cover", lambda: page_cover(None, posts, kpis)),
        ("summary", lambda: page_summary(None, posts, kpis)),
        ("trend", lambda: page_trend(None, posts, kpis)),
        ("platform", lambda: page_platform(None, posts, kpis)),
        ("content", lambda: page_content(None, posts, kpis)),
        ("schedule", lambda: page_schedule(None, posts, kpis)),
        ("viral", lambda: page_viral(None, posts, kpis)),
        ("data-quality", lambda: page_data_quality(None, posts, rejected, kpis)),
        ("method", lambda: page_method(None, posts, kpis)),
    ]
    with PdfPages(OUT) as pdf:
        for name, builder in pages:
            fig = builder()
            pdf.savefig(fig, facecolor=fig.get_facecolor())
            if dump_png:
                fig.savefig(png_dir / f"{name}.png", dpi=100, facecolor=fig.get_facecolor())
            plt.close(fig)

    print(f"wrote {OUT.relative_to(ROOT)}  pages={len(pages)}  size={OUT.stat().st_size/1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

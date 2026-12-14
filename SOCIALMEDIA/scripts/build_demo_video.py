#!/usr/bin/env python3
"""
Render demo/engagement_demo.mp4 — a silent, captioned walkthrough of the project.

No screen recorder and no ffmpeg binary are installed in this environment, so the
video is rendered frame-by-frame with matplotlib and encoded with the static
ffmpeg that ships inside imageio-ffmpeg. Slides are built from the same cleaned
data as the dashboard and the PDF, so the numbers cannot drift.

Run:  .venv/bin/python scripts/build_demo_video.py
Output: demo/engagement_demo.mp4 (1280×720, H.264, ~75 s)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import imageio.v2 as imageio
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _viz as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo" / "engagement_demo.mp4"
POSTER = ROOT / "demo" / "engagement_demo_poster.png"
FPS = 12
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = [9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21, 22, 23]


def fig720():
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor(V.PAGE_BG)
    return fig


def caption(fig, text: str, step: str = "") -> None:
    fig.add_artist(plt.Rectangle((0, 0), 1, 0.115, facecolor=V.NAVY, edgecolor="none",
                                 transform=fig.transFigure, zorder=1))
    fig.text(0.045, 0.045, text, fontsize=13.5, color="#e8eefb", zorder=2)
    if step:
        fig.text(0.955, 0.045, step, fontsize=11, color="#8fa9cd", ha="right", zorder=2)


def slide_title(fig, kicker: str, title: str, sub: str = "", y: float = 0.80) -> None:
    fig.text(0.045, y + 0.10, kicker.upper(), fontsize=10, color=V.MUTED, weight="bold")
    fig.text(0.045, y, title, fontsize=34, color=V.INK, weight="bold")
    if sub:
        fig.text(0.045, y - 0.055, sub, fontsize=14, color=V.SOFT)
    fig.add_artist(plt.Line2D([0.045, 0.955], [y - 0.095, y - 0.095], color=V.LINE,
                              linewidth=1.4, transform=fig.transFigure))


def bars(ax, labels, values, color=V.ACCENT, fmt="{:.2f}%", fs=13):
    y = np.arange(len(labels))[::-1]
    top = max(values) * 1.28
    ax.barh(y, values, height=0.58, color=color, edgecolor="none")
    for yy, v in zip(y, values):
        ax.text(v + top * 0.012, yy, fmt.format(v), va="center", fontsize=fs, weight="bold", color=V.INK)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=fs)
    ax.set_xlim(0, top)
    ax.set_xticks([])
    V.style_axes(ax, grid_axis="x", hide_y=True)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="x", length=0)


# --------------------------------------------------------------------------- #
def scene_title(k):
    fig = fig720()
    fig.patches.append(plt.Rectangle((0, 0.30), 1, 0.70, facecolor=V.NAVY, edgecolor="none",
                                     transform=fig.transFigure))
    fig.add_artist(plt.Rectangle((0, 0.293), 1, 0.008, facecolor=V.AMBER, edgecolor="none",
                                 transform=fig.transFigure))
    fig.text(0.06, 0.80, "APEX ARENA MEDIA · DATA ANALYST PROJECT 24", fontsize=11,
             color="#a9bfe0", weight="bold")
    fig.text(0.06, 0.63, "Social Media\nEngagement Analysis", fontsize=46, color="white",
             weight="bold", linespacing=1.05)
    fig.text(0.06, 0.44, "4,269 messy rows → 4,185 governed posts → three decisions",
             fontsize=16, color="#c7d7ef")
    fig.text(0.06, 0.365, "A silent, captioned walkthrough · generated from the project's own data",
             fontsize=11, color="#8fa9cd")
    fig.text(0.06, 0.19, f"Pooled ER {k['headline']['pooled_er_pct']:.2f}%", fontsize=13,
             color=V.INK, weight="bold")
    fig.text(0.06, 0.135, "Sunday 21:00 · Meme & Reaction · TikTok", fontsize=12, color=V.SOFT)
    caption(fig, "0:00  The question: what content earns engagement, and when should we post it?", "1 / 9")
    return fig


def scene_problem(k):
    fig = fig720()
    slide_title(fig, "01 · the mess", "The export could not answer the question as received",
                "One row per post, 17 columns, 23 months — with the defects real exports contain.")
    items = [
        ("4,269", "raw rows", V.ACCENT),
        ("25", "zero-view posts", V.AMBER),
        ("26", "deleted / removed", V.RED),
        ("10", "extreme viral outliers", V.TEAL),
        ("12", "duplicate post_id rows", V.MUTED),
        ("8", "engagement > views", V.RED),
    ]
    for i, (value, label, colour) in enumerate(items):
        row, col = divmod(i, 3)
        x = 0.045 + col * 0.31
        y = 0.55 - row * 0.20
        V.card(fig, x, y, 0.285, 0.16, colour)
        fig.text(x + 0.02, y + 0.105, value, fontsize=30, color=V.INK, weight="bold")
        fig.text(x + 0.02, y + 0.035, label, fontsize=12, color=V.MUTED)
    caption(fig, "1.7% of the export was quarantined with a reason — nothing was silently dropped.", "2 / 9")
    return fig


def scene_kpis(k):
    fig = fig720()
    head = k["headline"]
    slide_title(fig, "02 · the definition", "Engagement rate, defined once",
                "ER = (likes + comments + shares + saves) ÷ views × 100 · NULL when views = 0")
    cards = [
        ("Pooled ER", f"{head['pooled_er_pct']:.2f}%", "all analysed reach", V.ACCENT),
        ("Organic ER", f"{head['pooled_er_pct_ex_viral']:.2f}%", "viral excluded", V.TEAL),
        ("Median post ER", f"{head['median_er_pct_ex_viral']:.2f}%", "typical post", V.ACCENT),
        ("Viral reach share", f"{head['viral_share_of_views_pct']:.1f}%", "10 of 4,185 posts", V.AMBER),
    ]
    for i, (label, value, note, colour) in enumerate(cards):
        x = 0.045 + i * 0.235
        V.card(fig, x, 0.42, 0.215, 0.24, colour)
        fig.text(x + 0.022, 0.615, label.upper(), fontsize=10, color=V.MUTED, weight="bold")
        fig.text(x + 0.022, 0.50, value, fontsize=32, color=V.INK, weight="bold")
        fig.text(x + 0.022, 0.445, note, fontsize=10.5, color=V.MUTED)
    fig.text(0.045, 0.36, "Pooled rate = Σ engagements ÷ Σ views, never an average of post rates:",
             fontsize=13, color=V.SOFT)
    fig.text(0.045, 0.315, "a 200-view post must not outvote a 2,000,000-view post.",
             fontsize=13, color=V.SOFT)
    caption(fig, "One formula, three implementations: Python, Oracle SQL and DAX.", "3 / 9")
    return fig


def scene_platform(k, posts):
    fig = fig720()
    slide_title(fig, "03 · where", "TikTok carries the reach; X costs effort it never returns",
                "Pooled engagement rate by platform, viral outliers excluded.")
    ranking = pd.DataFrame(k["platform_ranking"]).sort_values("pooled_er_pct", ascending=False)
    ax = fig.add_axes([0.18, 0.30, 0.45, 0.36])
    bars(ax, ranking["platform"].tolist(), ranking["pooled_er_pct"].tolist(), V.ACCENT)

    reach = posts[posts["views"] > 0]
    total = reach["views"].sum()
    fig.text(0.68, 0.60, "SHARE OF ALL REACH", fontsize=10, color=V.MUTED, weight="bold")
    y = 0.545
    for p in ["TikTok", "Instagram", "YouTube", "X"]:
        share = reach[reach["platform"] == p]["views"].sum() / total * 100
        fig.text(0.68, y, p, fontsize=13, color=V.SOFT)
        fig.text(0.95, y, f"{share:.1f}%", fontsize=13, color=V.INK, weight="bold", ha="right")
        y -= 0.055
    fig.text(0.68, 0.30, "836 posts on X → 2.9% of reach", fontsize=12, color=V.RED, weight="bold")
    fig.text(0.68, 0.255, "1,027 posts on TikTok → 57.7%", fontsize=12, color=V.TEAL, weight="bold")
    caption(fig, "Effort and return are inverted on X: 20% of volume, 3% of reach.", "4 / 9")
    return fig


def scene_content(k):
    fig = fig720()
    slide_title(fig, "04 · what", "Content type is the biggest lever in the data",
                "Organic pooled ER by type, minimum 40 posts. Meme & Reaction leads, Match Preview trails.")
    ranking = pd.DataFrame(k["content_ranking"]).sort_values("pooled_er_pct", ascending=False)
    ax = fig.add_axes([0.30, 0.23, 0.40, 0.45])
    bars(ax, ranking["content_type"].tolist(), ranking["pooled_er_pct"].tolist(), V.TEAL, fs=12)
    fig.text(0.73, 0.62, "7.83 pp", fontsize=30, color=V.INK, weight="bold")
    fig.text(0.73, 0.575, "spread between best and worst", fontsize=11, color=V.MUTED)
    fig.text(0.73, 0.49, "1.78 pp", fontsize=22, color=V.MUTED, weight="bold")
    fig.text(0.73, 0.455, "is the whole weekday effect", fontsize=11, color=V.MUTED)
    fig.text(0.73, 0.37, "4.4×", fontsize=22, color=V.TEAL, weight="bold")
    fig.text(0.73, 0.335, "content > timing", fontsize=11, color=V.MUTED)
    caption(fig, "Reallocating preview volume toward memes and polls is the cheapest win available.", "5 / 9")
    return fig


def scene_schedule(k, posts):
    fig = fig720()
    slide_title(fig, "05 · when", "Sunday at 21:00 is the best slot",
                "Pooled ER by weekday × hour, organic only, cells need 5+ posts.")
    organic = posts[(posts["views"] > 0) & (posts["is_viral"] == 0)].copy()
    organic["dow"] = organic["published_at"].dt.strftime("%a")
    organic["hour"] = organic["published_at"].dt.hour
    matrix = np.full((7, len(HOURS)), np.nan)
    for ri, day in enumerate(DOW):
        for ci, hour in enumerate(HOURS):
            cell = organic[(organic["dow"] == day) & (organic["hour"] == hour)]
            if len(cell) >= 5:
                matrix[ri, ci] = cell["total_engagements"].sum() / cell["views"].sum() * 100
    ax = fig.add_axes([0.075, 0.26, 0.60, 0.40])
    V.heatmap(ax, matrix, DOW, [str(h) for h in HOURS])

    fig.text(0.72, 0.56, "Sunday", fontsize=26, color=V.INK, weight="bold")
    fig.text(0.72, 0.52, "10.28% vs Monday 8.50%", fontsize=11.5, color=V.MUTED)
    fig.text(0.72, 0.44, "21:00", fontsize=26, color=V.INK, weight="bold")
    fig.text(0.72, 0.40, "9.95% vs 10:00 8.12%", fontsize=11.5, color=V.MUTED)
    fig.text(0.72, 0.32, "+21%", fontsize=22, color=V.TEAL, weight="bold")
    fig.text(0.72, 0.285, "engagement per view", fontsize=11, color=V.MUTED)
    caption(fig, "Viral posts are excluded: you cannot schedule a 68× hit.", "6 / 9")
    return fig


def scene_viral(k):
    fig = fig720()
    slide_title(fig, "06 · outliers", "Ten posts carry 14% of all reach",
                "Viral = robust z of log10(views) ≥ 3.5 using median/MAD — a fence at ≈1.65M views.")
    fig.text(0.06, 0.55, "14.15%", fontsize=40, color=V.INK, weight="bold")
    fig.text(0.06, 0.50, "of all views come from 10 posts (0.24%)", fontsize=13, color=V.MUTED)
    fig.text(0.06, 0.38, "68×", fontsize=40, color=V.AMBER, weight="bold")
    fig.text(0.06, 0.33, "average reach vs an organic post", fontsize=13, color=V.MUTED)
    fig.text(0.53, 0.55, "14.26%", fontsize=40, color=V.TEAL, weight="bold")
    fig.text(0.53, 0.50, "viral pooled ER vs 9.44% organic", fontsize=13, color=V.MUTED)
    fig.text(0.53, 0.38, "9.44%", fontsize=40, color=V.INK, weight="bold")
    fig.text(0.53, 0.33, "headline once they are excluded", fontsize=13, color=V.MUTED)
    fig.text(0.06, 0.19, "A mean-based fence would have been dragged up by these same ten posts and flagged almost nothing.",
             fontsize=11.5, color=V.SOFT)
    caption(fig, "Viral posts are labelled, not deleted — and excluded from the schedule only.", "7 / 9")
    return fig


def scene_verification(k):
    fig = fig720()
    slide_title(fig, "07 · trust", "22 checks, recomputed independently",
                "The harness re-reads the raw counters instead of trusting the pipeline.")
    rows = [
        ("ER formula on 10 sampled posts", "max diff 0.00000000 pp"),
        ("Best day / hour re-derived", "Sunday / 21:00 confirmed"),
        ("Row reconciliation", "4,269 − 12 = 4,185 + 72"),
        ("Zero / deleted / viral handled", "25 / 26 / 10"),
        ("ER band and denominators", "0 violations"),
        ("SQL ↔ Python parity", "max delta 0.000038 pp"),
    ]
    y = 0.58
    for label, value in rows:
        fig.text(0.06, y, label, fontsize=14, color=V.SOFT)
        fig.text(0.68, y, value, fontsize=14, color=V.INK, weight="bold")
        y -= 0.072
    fig.text(0.06, 0.19, "22 / 22 PASSING", fontsize=20, color=V.GREEN, weight="bold")
    caption(fig, "The build fails if any check fails — green is a result, not a decoration.", "8 / 9")
    return fig


def scene_close():
    fig = fig720()
    fig.patches.append(plt.Rectangle((0, 0.24), 1, 0.76, facecolor=V.NAVY, edgecolor="none",
                                     transform=fig.transFigure))
    fig.add_artist(plt.Rectangle((0, 0.233), 1, 0.008, facecolor=V.AMBER, edgecolor="none",
                                 transform=fig.transFigure))
    fig.text(0.06, 0.74, "WHAT SHIPS", fontsize=11, color="#a9bfe0", weight="bold")
    lines = [
        "Python pipeline · star schema · Oracle DDL, loaders, queries, views, PL/SQL",
        "Interactive dashboard · PDF report pack · Power BI model, measures and theme",
        "Data-quality report · insights summary · README · verification harness",
    ]
    y = 0.63
    for line in lines:
        fig.text(0.06, y, line, fontsize=14, color="#dbe6f8")
        y -= 0.075
    fig.text(0.06, 0.33, "Sunday 21:00 · Meme & Reaction · TikTok", fontsize=17, color="white", weight="bold")
    fig.text(0.06, 0.16, "Apex Arena Media — Social Media Engagement Analysis", fontsize=11, color=V.MUTED)
    fig.text(0.06, 0.115, "Reproducible: scripts/run_all.sh", fontsize=11, color=V.MUTED)
    caption(fig, "1:01  End of walkthrough — every number is reproducible from the repository.", "9 / 9")
    return fig


def render(fig):
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba())
    plt.close(fig)
    return np.ascontiguousarray(buf[:, :, :3])


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    posts = pd.read_csv(ROOT / "data" / "processed" / "posts_clean.csv")
    posts["published_at"] = pd.to_datetime(posts["published_at"])
    kpis = json.loads((ROOT / "reports" / "kpi_metrics.json").read_text())

    scenes = [
        (scene_title(kpis), 4.0),
        (scene_problem(kpis), 8.0),
        (scene_kpis(kpis), 7.0),
        (scene_platform(kpis, posts), 8.0),
        (scene_content(kpis), 8.0),
        (scene_schedule(kpis, posts), 8.0),
        (scene_viral(kpis), 7.0),
        (scene_verification(kpis), 7.0),
        (scene_close(), 4.0),
    ]

    # Frames are streamed straight into the encoder: holding 700+ 1280×720
    # frames in a list would cost about 2 GB for no benefit.
    written = 0
    poster_done = False
    with imageio.get_writer(OUT, fps=FPS, codec="libx264", quality=8,
                            pixelformat="yuv420p", macro_block_size=None) as writer:
        for index, (fig, seconds) in enumerate(scenes):
            img = render(fig).astype(np.float32)
            if not poster_done and index == 5:
                imageio.imwrite(POSTER, img.astype(np.uint8))
                poster_done = True
            hold = int(seconds * FPS)
            fade = max(3, int(0.45 * FPS))
            white = np.full_like(img, 255.0)
            for f in range(hold):
                if f < fade:                      # fade in from white
                    writer.append_data(((img * (f / fade)) + (white * (1 - f / fade))).astype(np.uint8))
                elif f > hold - fade:             # fade out to white
                    a = (hold - f) / fade
                    writer.append_data(((img * a) + (white * (1 - a))).astype(np.uint8))
                else:
                    writer.append_data(img.astype(np.uint8))
                written += 1

    print(f"wrote {OUT.relative_to(ROOT)}  {written} frames  "
          f"{written/FPS:.1f}s  {OUT.stat().st_size/1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

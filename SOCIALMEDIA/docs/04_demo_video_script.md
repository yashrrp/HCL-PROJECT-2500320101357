# 04 — Demo Video

**The video is produced:** [`demo/engagement_demo.mp4`](../demo/engagement_demo.mp4) —
1280×720, H.264, 12 fps, **61 seconds, silent with on-screen captions**, 1.4 MB.
Poster frame: [`demo/engagement_demo_poster.png`](../demo/engagement_demo_poster.png).

It is generated, not screen-recorded: `scripts/build_demo_video.py` renders every
frame with matplotlib from `data/processed/posts_clean.csv` and
`reports/kpi_metrics.json`, then encodes with the static ffmpeg that ships inside
`imageio-ffmpeg`. That matters for a submission — the numbers in the video cannot
drift from the numbers in the report, because they are read from the same files
on every build.

Rebuild it:

```bash
.venv/bin/python scripts/build_demo_video.py     # ~30 s
```

---

## What is in the video

| Time | Scene | Message |
|---|---|---|
| 0:00–0:04 | Title | 4,269 messy rows → 4,185 governed posts → three decisions |
| 0:04–0:12 | The mess | 4,269 raw · 25 zero-view · 26 deleted · 10 viral · 12 duplicates · 8 impossible ER |
| 0:12–0:19 | The definition | ER = engagements ÷ views × 100, NULL when views = 0; pooled 10.13%, organic 9.44%, median 6.76% |
| 0:19–0:27 | Where | Platform ER: TikTok 11.12% down to X 3.08%; X = 20% of effort, 2.9% of reach |
| 0:27–0:35 | What | Content ranking: Meme & Reaction 13.83% … Match Preview 6.00%; 7.83 pp spread vs 1.78 pp timing effect |
| 0:35–0:43 | When | Weekday × hour heatmap; Sunday 10.28%, 21:00 9.95%, +21% per view |
| 0:43–0:50 | Outliers | 10 posts = 14.15% of reach, 68× average reach, 14.26% ER vs 9.44% organic |
| 0:50–0:57 | Trust | 22/22 checks, ER recomputed on 10 posts (0.00000000 pp diff), SQL↔Python parity |
| 0:57–1:01 | Close | What ships: pipeline, SQL, dashboard, PDF, Power BI model, verification |

The narration text for each scene lives in the scene functions of
`scripts/build_demo_video.py`, so editing the video is editing one file.

## Why it is silent

No text-to-speech voice is available in this environment, and a synthetic voice
over technical content ages badly. Captions carry the full argument and stay
readable at any playback speed, which is also kinder for a reviewer skimming.

## If you want a narrated, 3-minute screen recording

The silent video satisfies the deliverable, but a live walkthrough scores better
with a human assessor. The original shot list still works:

1. Open `dashboard/index.html` served on `localhost:3000` (or `reports/Apex_Media_Engagement_Report.pdf`).
2. Follow the chapter order above; the numbers on screen will match the video scene by scene.
3. Say the formula out loud once: *"engagements divided by views, times one hundred."*
4. Say the limitation once: *"observational data — the schedule finding is an association, not a proven cause."*
5. End on the verification terminal: `.venv/bin/python scripts/verify_kpis.py` exiting 0.

Record at 1080p, 30 fps, terminal font ≥ 16 pt, browser at 100% zoom in a
1440×900 window, notifications off. Title suggestion:
*"Social Media Engagement Analysis — 4,269 messy rows to one decision-ready model."*

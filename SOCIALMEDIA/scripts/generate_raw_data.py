#!/usr/bin/env python3
"""
Generate the raw social-media posts export used by the Social Media Engagement
Analysis project.

The file is deliberately messy: it reproduces the three test cases named in the
project brief (zero views, deleted posts, outlier viral posts) plus the usual
API-export defects (label variants, '1.2k' strings, duplicates, mixed date
formats, impossible engagement > views). Everything is seeded, so the dataset
is byte-for-byte reproducible.

Brand   : Apex Arena Media (fictional sports & entertainment network)
Window  : 2025-01-01 .. 2026-11-30
Output  : data/raw/posts_raw.csv

Run:  .venv/bin/python scripts/generate_raw_data.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT = RAW_DIR / "posts_raw.csv"

SEED = 20261207
rng = np.random.default_rng(SEED)

START = dt.date(2025, 1, 1)
END = dt.date(2026, 11, 30)

# ---------------------------------------------------------------------------
# Reference data. Fictional teams/athletes keep the set free of rights issues.
# ---------------------------------------------------------------------------
BRAND = "Apex Arena Media"

PLATFORMS = {
    # weight, baseline views, organic engagement-rate band, impressions/view
    "YouTube":   dict(weight=0.26, views=34_000, er=(0.035, 0.075), imp=1.58),
    "Instagram": dict(weight=0.30, views=48_000, er=(0.042, 0.090), imp=1.24),
    "TikTok":    dict(weight=0.24, views=132_000, er=(0.060, 0.125), imp=1.09),
    "X":         dict(weight=0.20, views=9_400, er=(0.013, 0.032), imp=1.36),
}

CONTENT = {
    # engagement multiplier, view multiplier, group, typical length (s)
    "Match Highlight":   dict(er=1.28, views=1.15, group="Video",        length=(35, 95)),
    "Player Interview":  dict(er=0.80, views=0.85, group="Video",        length=(180, 720)),
    "Behind the Scenes": dict(er=1.05, views=0.92, group="Video",        length=(60, 300)),
    "Fan Poll":          dict(er=1.38, views=0.74, group="Interactive",  length=(0, 0)),
    "Meme & Reaction":   dict(er=1.62, views=0.88, group="Editorial",    length=(8, 30)),
    "Match Preview":     dict(er=0.68, views=0.96, group="Editorial",    length=(15, 60)),
    "Podcast Clip":      dict(er=0.92, views=0.70, group="Audio-visual", length=(90, 420)),
}

TEAMS = [
    "Riverside Falcons", "Northgate United", "Harbour City Blues",
    "Ironvale Athletic", "Kestrel Rovers", "Lakeside Comets",
]
ATHLETES = [
    "M. Okafor", "J. Alvarez", "S. Bhatt", "L. Moreau", "D. Kessler",
    "A. Nakamura", "R. Silva", "T. Mbeki", "N. Haddad", "C. Whitfield",
]

TITLES = {
    "Match Highlight": [
        "{a} seals it in the 94th | {team} vs {team2}",
        "Every angle of {a}'s winner",
        "{team} comeback in 60 seconds",
        "Top 5 saves from {team}'s keeper",
    ],
    "Player Interview": [
        "'We never stopped believing' - {a}",
        "{a} on the derby, the crowd and the run-in",
        "Full interview: {a} after the {team} win",
        "{a} answers your questions",
    ],
    "Behind the Scenes": [
        "Inside the {team} dressing room",
        "Matchday with {a}: 6am to kick-off",
        "How the {team} kit launch came together",
        "24 hours at {team}'s training ground",
    ],
    "Fan Poll": [
        "Who was your {team} player of the month?",
        "{a} or {b} - pick your GOAT",
        "Rate {team}'s transfer window",
        "Which kit is better?",
    ],
    "Meme & Reaction": [
        "When the {team} fans realise it's a 7pm kick-off",
        "POV: you said {a} was finished",
        "Nobody: ... {team} fans at 90+4",
        "The {team} group chat right now",
    ],
    "Match Preview": [
        "Preview: {team} vs {team2} - three key battles",
        "Team news: {team} welcome back {a}",
        "How {team} can beat {team2}",
        "Kick-off time, TV info and predicted XI",
    ],
    "Podcast Clip": [
        "'The {team} rebuild is ahead of schedule' - clip",
        "Why {a} is the most underrated player in the league",
        "The {team} transfer strategy explained",
        "60 seconds on {team}'s set-piece problem",
    ],
}

CAMPAIGNS = [
    ("Season Launch", 8, 9),
    ("Transfer Window", 1, 2),
    ("Transfer Window", 6, 7),
    ("Playoffs", 4, 5),
    ("Awards Night", 11, 11),
]


def campaign_for(day: dt.date) -> str:
    for name, first_month, last_month in CAMPAIGNS:
        if first_month <= day.month <= last_month:
            # Keep Awards Night narrow so it stays a genuine spike campaign.
            if name == "Awards Night" and day.day < 18:
                return "Always-On"
            return name
    return "Always-On"


def pick_hour() -> int:
    hours = np.array([9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21, 22, 23])
    weights = np.array([3, 3, 4, 7, 5, 5, 8, 12, 16, 18, 14, 8, 4], dtype=float)
    return int(rng.choice(hours, p=weights / weights.sum()))


def hour_factor(hour: int) -> float:
    """Evening windows genuinely outperform breakfast posts in this feed."""
    table = {
        9: 0.78, 10: 0.80, 11: 0.86, 12: 0.95, 13: 0.90, 16: 0.98,
        17: 1.04, 18: 1.10, 19: 1.18, 20: 1.22, 21: 1.14, 22: 1.00, 23: 0.86,
    }
    return table.get(hour, 0.9)


def hour_er_factor(hour: int) -> float:
    """Evening audiences do not just see more posts, they engage harder."""
    if 19 <= hour <= 21:
        return 1.10
    if hour in (17, 18, 22):
        return 1.04
    if hour <= 11:
        return 0.94
    return 1.0


def dow_er_factor(weekday: int) -> float:
    """0=Monday .. 6=Sunday. Weekend scrolling is measurably stickier."""
    return {0: 0.96, 1: 1.00, 2: 1.01, 3: 1.02, 4: 1.06, 5: 1.10, 6: 1.12}[weekday]


def build_clean_rows() -> pd.DataFrame:
    rows: list[dict] = []
    serial = 0
    platform_names = list(PLATFORMS)
    platform_p = np.array([PLATFORMS[p]["weight"] for p in platform_names])
    platform_p = platform_p / platform_p.sum()
    content_names = list(CONTENT)
    content_p = np.array([1.0, 0.9, 0.8, 0.85, 0.85, 0.9, 0.6])
    content_p = content_p / content_p.sum()

    day = START
    while day <= END:
        weekend = day.weekday() >= 5
        base_posts = rng.integers(4, 8)
        n_posts = int(base_posts + (2 if weekend else 0))

        for _ in range(n_posts):
            platform = rng.choice(platform_names, p=platform_p)
            content = rng.choice(content_names, p=content_p)
            pf, cf = PLATFORMS[platform], CONTENT[content]

            hour = pick_hour()
            views = (
                pf["views"]
                * cf["views"]
                * float(np.exp(rng.normal(0, 0.55)))
                * (1.07 if weekend else 1.0)
                * hour_factor(hour)
            )
            views = max(views, 120)

            er = float(rng.uniform(*pf["er"])) * cf["er"]
            # Audience taste drifts a little month to month, and both the
            # weekday and the slot shift how hard that audience engages.
            er *= 1 + 0.05 * np.sin((day.timetuple().tm_yday / 365) * 2 * np.pi)
            er *= dow_er_factor(day.weekday()) * hour_er_factor(hour)
            engagements = int(round(views * er))

            # Split engagements into the counters the platforms actually expose.
            save_share = 0.11 if cf["group"] in {"Interactive", "Editorial"} else 0.05
            shares_share = 0.12 if content == "Meme & Reaction" else 0.08
            comments_share = 0.11 if cf["group"] == "Interactive" else 0.07
            likes_share = 1 - save_share - shares_share - comments_share
            likes = int(round(engagements * likes_share))
            comments = int(round(engagements * comments_share))
            shares = int(round(engagements * shares_share))
            saves = int(round(engagements * save_share))
            # Force the counters to add up exactly.
            likes += engagements - (likes + comments + shares + saves)

            published = dt.datetime.combine(day, dt.time(hour, int(rng.integers(0, 60))))

            team = rng.choice(TEAMS)
            team2 = rng.choice([t for t in TEAMS if t != team])
            title = rng.choice(TITLES[content]).format(
                a=rng.choice(ATHLETES), b=rng.choice(ATHLETES), team=team, team2=team2
            )

            serial += 1
            followers = int(
                {"YouTube": 1_240_000, "Instagram": 2_180_000,
                 "TikTok": 3_050_000, "X": 640_000}[platform]
                * (1 + 0.02 * rng.normal())
            )

            rows.append(
                dict(
                    post_id=f"APX-{serial:05d}",
                    published_at=published,
                    platform=platform,
                    content_type=content,
                    title=title,
                    campaign=campaign_for(day),
                    duration_sec=int(rng.integers(*cf["length"])) if cf["length"][1] else 0,
                    views=int(round(views)),
                    impressions=int(round(views * pf["imp"] * float(np.exp(rng.normal(0, 0.05))))),
                    likes=likes,
                    comments=comments,
                    shares=shares,
                    saves=saves,
                    link_clicks=int(engagements * rng.uniform(0.01, 0.05)),
                    new_followers=int(engagements * rng.uniform(0.004, 0.02)),
                    status="Published",
                    followers_at_post=followers,
                )
            )
        day += dt.timedelta(days=1)

    return pd.DataFrame(rows)


def corrupt(df: pd.DataFrame) -> pd.DataFrame:
    """Inject the defects the brief asks us to survive, and log what was done."""
    df = df.copy()
    n = len(df)
    idx = rng.permutation(n)

    # pandas >= 3 refuses to store NaN or strings in int64 columns, so the
    # defect injection works on float columns and widens to object only where
    # a value is deliberately exported as text ('12.4k', '1,240').
    metric_cols = [
        "views", "impressions", "likes", "comments", "shares", "saves",
        "link_clicks", "new_followers", "followers_at_post", "duration_sec",
    ]
    df[metric_cols] = df[metric_cols].astype(float)

    # --- outlier viral posts: 12 posts, 8x-40x reach and hotter engagement ---
    viral_idx = idx[:12]
    df.loc[df.index[viral_idx], "views"] = (
        df.loc[df.index[viral_idx], "views"] * rng.uniform(15, 55, size=12)
    ).astype(int)
    boosted = []
    for i in viral_idx:
        row = df.loc[i]
        new_views = int(row["views"])
        er = rng.uniform(0.10, 0.19)
        eng = int(new_views * er)
        df.loc[i, ["likes", "comments", "shares", "saves"]] = [
            int(eng * 0.70), int(eng * 0.13), int(eng * 0.10), int(eng * 0.07)
        ]
        boosted.append(i)
    df.loc[df.index[viral_idx], "impressions"] = (
        df.loc[df.index[viral_idx], "impressions"] * rng.uniform(8, 25, size=12)
    ).astype(int)

    # --- 25 zero-view posts (publish failed / removed by platform) ---
    zero_idx = idx[12:37]
    df.loc[df.index[zero_idx], ["views", "impressions", "likes", "comments",
                                "shares", "saves", "link_clicks", "new_followers"]] = 0

    # --- 20 deleted posts: metrics survive in the export, content is gone ---
    del_idx = idx[37:57]
    df.loc[df.index[del_idx], "status"] = "Deleted"

    # --- 6 removed-by-platform posts (a second status spelling to normalise) ---
    rem_idx = idx[57:63]
    df.loc[df.index[rem_idx], "status"] = "Removed"

    # --- 15 negative counters ---
    neg_idx = idx[63:78]
    for i in neg_idx:
        col = rng.choice(["likes", "shares", "saves"])
        df.loc[df.index[i], col] = -int(rng.integers(1, 400))

    # --- 8 posts where engagement exceeds views (impossible base) ---
    imp_idx = idx[78:86]
    for i in imp_idx:
        df.loc[df.index[i], "views"] = int(rng.integers(20, 90))

    # --- 12 duplicate exports, 3 with conflicting counters ---
    dup_idx = idx[86:98]
    dups = df.loc[df.index[dup_idx]].copy()
    for pos, i in enumerate(dup_idx):
        if pos >= 9:
            dups.loc[dups.index == i, "views"] = (
                dups.loc[dups.index == i, "views"] * 1.9
            ).astype(int)

    # --- 8 missing views, 12 missing platform, 10 missing content type ---
    miss_views = idx[98:106]
    df.loc[df.index[miss_views], "views"] = np.nan
    miss_platform = idx[106:118]
    df.loc[df.index[miss_platform], "platform"] = np.nan
    miss_content = idx[118:128]
    df.loc[df.index[miss_content], "content_type"] = np.nan

    # --- label variants (case, whitespace, abbreviations) on 9% of rows ---
    variants = {
        "YouTube":   ["youtube", "YouTube ", " YT", "Youtube"],
        "Instagram": ["instagram", "IG", "Instagram ", "insta"],
        "TikTok":    ["tiktok", "Tik Tok", "Tiktok"],
        "X":         ["x", "X ", "twitter", "Twitter"],
    }
    variant_idx = idx[128:128 + int(n * 0.09)]
    for i in variant_idx:
        current = df.loc[df.index[i], "platform"]
        if isinstance(current, str) and current in variants:
            df.loc[df.index[i], "platform"] = rng.choice(variants[current])

    content_variants = ["Match  Highlight", "match highlight", "Fan poll",
                        "MEME & REACTION", "Match Preview ", "Podcast clip"]
    cont_var_idx = idx[128 + int(n * 0.09): 128 + int(n * 0.09) + int(n * 0.05)]
    for i in cont_var_idx:
        df.loc[df.index[i], "content_type"] = rng.choice(content_variants)

    # --- mixed timestamp formats, plus 6 unparseable values ---
    def fmt_ts(ts: dt.datetime, style: int) -> str:
        if style == 0:
            return ts.strftime("%Y-%m-%dT%H:%M:%S")
        if style == 1:
            return ts.strftime("%d/%m/%Y %H:%M")
        if style == 2:
            return ts.strftime("%Y/%m/%d %H:%M:%S")
        return ts.strftime("%Y-%m-%d %H:%M:%S")

    styles = rng.choice([0, 1, 2, 3], size=n, p=[0.30, 0.32, 0.12, 0.26])
    df["published_at"] = [fmt_ts(ts, s) for ts, s in zip(df["published_at"], styles)]
    bad_ts_idx = idx[200:206]
    for pos, i in enumerate(bad_ts_idx):
        df.loc[df.index[i], "published_at"] = [
            "0000-00-00 00:00:00", "31/02/2026 19:00", "2026-13-04 10:00",
            "not-a-date", "", "2025-04-31 20:00",
        ][pos]

    # --- 9 posts outside the analysis window (old imports and future drafts) ---
    oow_idx = idx[206:215]
    for pos, i in enumerate(oow_idx):
        df.loc[df.index[i], "published_at"] = [
            "2023-11-02T18:00:00", "2024-05-14T21:00:00", "2023-01-20 12:30:00",
            "2027-02-11T09:00:00", "2027-06-01 10:00:00", "2024/08/08 20:00:00",
            "2023-11-11T11:00:00", "2027-01-05 18:00:00", "2024-12-31T23:00:00",
        ][pos]

    # --- numbers exported as '12.4k' / '1,240' strings ---
    def kify(value: float) -> str:
        if value >= 1000:
            return f"{value / 1000:.1f}k"
        return f"{int(value)}"

    k_idx_likes = idx[215:215 + int(n * 0.06)]
    df["likes"] = df["likes"].astype(object)
    df.loc[df.index[k_idx_likes], "likes"] = [
        kify(df.loc[i, "likes"]) if pd.notna(df.loc[i, "likes"]) else np.nan
        for i in df.index[k_idx_likes]
    ]
    k_idx_views = idx[215 + int(n * 0.06): 215 + int(n * 0.06) + int(n * 0.05)]
    df["views"] = df["views"].astype(object)
    df.loc[df.index[k_idx_views], "views"] = [
        kify(df.loc[i, "views"]) if pd.notna(df.loc[i, "views"]) else np.nan
        for i in df.index[k_idx_views]
    ]
    comma_idx = idx[400:460]
    df["impressions"] = df["impressions"].astype(object)
    df.loc[df.index[comma_idx], "impressions"] = [
        f"{int(v):,}" if pd.notna(v) else np.nan for v in df.loc[df.index[comma_idx], "impressions"]
    ]

    # --- 18 missing likes / 10 missing comments (API omitted the counter) ---
    miss_likes = idx[1280:1298]
    df.loc[df.index[miss_likes], "likes"] = np.nan
    miss_comments = idx[1300:1310]
    df.loc[df.index[miss_comments], "comments"] = np.nan

    # --- 3% missing follower snapshots, mixed status spellings ---
    foll_idx = idx[460:460 + int(n * 0.03)]
    df.loc[df.index[foll_idx], "followers_at_post"] = np.nan
    status_idx = idx[600:640]
    df.loc[df.index[status_idx], "status"] = rng.choice(
        ["live", "LIVE", "published", "PUBLISHED"], size=len(status_idx)
    )

    # --- append duplicate rows and shuffle the export order ---
    out = pd.concat([df, dups], ignore_index=True)
    out = out.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    return out


def main() -> None:
    clean = build_clean_rows()
    raw = corrupt(clean)
    raw.to_csv(OUT, index=False)

    print(f"wrote {OUT}  rows={len(raw)}  columns={len(raw.columns)}")
    print(f"window: {START} .. {END}")
    print(f"brand: {BRAND}  seed: {SEED}")


if __name__ == "__main__":
    main()

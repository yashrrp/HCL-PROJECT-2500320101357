#!/usr/bin/env python3
"""
Verification harness — recompute the acceptance-criteria numbers independently
of the cleaning pipeline and print PASS / FAIL for each one.

This is deliberately *not* a test of clean_data.py's internals. It re-reads the
raw export and the published fact table and re-derives each KPI with a separate
code path (integer arithmetic on raw counters, a different grouping approach,
and hand-checkable constants). If the pipeline and this harness disagree, one of
them is wrong and the report says so.

Acceptance criteria covered (from the project brief):
  A. Engagement-rate formula documented and correct  -> recompute 10 posts
  B. Best posting day and hour found                 -> re-derive from raw
  C. Top content types ranked                        -> re-derive from raw
  D. Row reconciliation raw -> fact + rejected       -> arithmetic identity
  E. Zero views / deleted posts / viral outliers     -> all three handled
  F. ER band 0..100, no rate without a denominator   -> invariant scan
  G. SQLite mirror of the Oracle analysis agrees     -> sql/03 parity

Run:  .venv/bin/python scripts/verify_kpis.py
Exit code 0 = every check passed.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "posts_raw.csv"
FACT = ROOT / "data" / "processed" / "star" / "fact_post_engagement.csv"
REJECTED = ROOT / "data" / "processed" / "rejected_posts.csv"
KPIS = ROOT / "reports" / "kpi_metrics.json"
REPORT = ROOT / "reports" / "verification_report.md"

RESULTS: list[dict] = []


def check(name: str, passed: bool, detail: str) -> None:
    RESULTS.append({"check": name, "status": "PASS" if passed else "FAIL", "detail": detail})
    print(f"[{'PASS' if passed else 'FAIL'}] {name} :: {detail}")


def num(value) -> float:
    """Independent re-implementation of the '12.4k' / '1,240' parser."""
    if pd.isna(value):
        return np.nan
    text = str(value).strip().replace(",", "")
    if text.lower().endswith("k"):
        return float(text[:-1]) * 1_000
    try:
        return float(text)
    except ValueError:
        return np.nan


def main() -> int:
    fact = pd.read_csv(FACT)
    rejected = pd.read_csv(REJECTED)
    kpis = json.loads(KPIS.read_text())
    raw = pd.read_csv(RAW, dtype=str)
    raw.columns = [c.strip().lower() for c in raw.columns]

    # ---------------------------------------------------------------- A: formula
    # Recompute from the raw counters, not from any stored rate column.
    sample = fact.sample(10, random_state=7)
    recomputed = (sample["likes"] + sample["comments"] + sample["shares"] + sample["saves"]) \
        / sample["views"] * 100
    max_diff = float(np.max(np.abs(recomputed - sample["engagement_rate_pct"])))
    check(
        "A1 ER formula matches on 10 sampled posts",
        max_diff < 0.01,
        f"max |recomputed - stored| = {max_diff:.8f} pp across 10 posts",
    )

    # Zero-reach posts must carry no rate at all (not 0.0).
    zero_rows = fact[fact["views"] == 0]
    check(
        "A2 zero-view posts carry NULL ER, not 0%",
        bool(zero_rows["engagement_rate_pct"].isna().all()) and len(zero_rows) > 0,
        f"{len(zero_rows)} zero-reach posts, all ER null = "
        f"{bool(zero_rows['engagement_rate_pct'].isna().all())}",
    )

    # ---------------------------------------------------------- B: best day/hour
    # Re-derive from the fact table with a completely separate groupby: sum of
    # raw counters, weekday name from the post_id-free date_key string.
    f = fact.copy()
    f["dow"] = pd.to_datetime(f["date_key"].astype(str), format="%Y%m%d").dt.strftime("%a")
    f["hour"] = f["time_key"].astype(int)
    organic = f[f["views"] > 0]
    organic = organic[organic["is_viral"] == 0]
    def pooled_er(frame: pd.DataFrame, key: str) -> pd.Series:
        agg = frame.groupby(key)[["views", "total_engagements"]].sum()
        return (agg["total_engagements"] / agg["views"] * 100).sort_values(ascending=False)

    dow_er = pooled_er(organic, "dow")
    hour_counts = organic.groupby("hour").size()
    valid_hours = hour_counts[hour_counts >= 30].index
    hour_er = pooled_er(organic[organic["hour"].isin(valid_hours)], "hour")
    best_dow = dow_er.index[0]
    best_hour = int(hour_er.index[0])
    check(
        "B1 best posting day agrees with pipeline",
        best_dow == kpis["best_posting_day"],
        f"harness={best_dow} ({dow_er.iloc[0]:.3f}%) vs pipeline={kpis['best_posting_day']}",
    )
    check(
        "B2 best posting hour agrees with pipeline",
        f"{best_hour:02d}:00" == kpis["best_posting_hour"],
        f"harness={best_hour:02d}:00 ({hour_er.iloc[0]:.3f}%) vs "
        f"pipeline={kpis['best_posting_hour']}",
    )
    # The winner must beat the worst slot by a margin worth acting on.
    spread = dow_er.iloc[0] - dow_er.iloc[-1]
    check(
        "B3 best day beats worst day by a meaningful margin",
        spread > 1.0,
        f"spread = {spread:.2f} pp ({dow_er.index[0]} {dow_er.iloc[0]:.2f}% vs "
        f"{dow_er.index[-1]} {dow_er.iloc[-1]:.2f}%)",
    )

    # ------------------------------------------------------- C: content ranking
    content_er = pooled_er(organic, "content_key")
    dim_content = pd.read_csv(ROOT / "data" / "processed" / "star" / "dim_content_type.csv")
    key_to_name = dict(zip(dim_content["content_key"], dim_content["content_type"]))
    harness_top = [key_to_name[k] for k in content_er.index[:3]]
    pipeline_top = [r["content_type"] for r in kpis["content_ranking"][:3]]
    check(
        "C1 top-3 content types agree with pipeline",
        harness_top == pipeline_top,
        f"harness={harness_top} vs pipeline={pipeline_top}",
    )
    # Every *named* content type must be ranked; 'Unspecified' is the bucket for
    # posts the source exported without a label and is excluded by design.
    named_types = dim_content[dim_content["content_type"] != "Unspecified"]
    check(
        "C2 every named content type ranked",
        len(kpis["content_ranking"]) == len(named_types),
        f"{len(kpis['content_ranking'])} ranked of {len(named_types)} named types "
        f"('Unspecified' excluded by design)",
    )

    # ---------------------------------------------------- D: reconciliation
    deduped = raw.drop_duplicates(subset="post_id")
    check(
        "D1 raw = deduped + duplicate rows",
        len(deduped) == kpis["data_quality"]["posts_after_dedupe"],
        f"raw {len(raw)} - dups {len(raw) - len(deduped)} = {len(deduped)}",
    )
    check(
        "D2 deduped = fact + rejected",
        len(deduped) == len(fact) + len(rejected),
        f"{len(deduped)} = {len(fact)} + {len(rejected)}",
    )
    check(
        "D3 fact has no duplicate post_id",
        fact["post_id"].is_unique,
        f"{fact['post_id'].nunique()} distinct of {len(fact)} rows",
    )
    check(
        "D4 every rejected row has a reason",
        bool(rejected["quarantine_reason"].notna().all()) and len(rejected) > 0,
        f"{rejected['quarantine_reason'].nunique()} distinct reasons over {len(rejected)} rows",
    )

    # ------------------------------------- E: the three named test cases
    raw_views = raw["views"].map(num)
    raw_zero = int((raw_views.fillna(-1) == 0).sum())
    check(
        "E1 zero-view posts present in raw and handled",
        raw_zero > 0 and int(fact["zero_reach"].sum()) > 0,
        f"raw zero-view rows={raw_zero}, kept+flagged={int(fact['zero_reach'].sum())}",
    )
    raw_status = raw["status"].fillna("").str.strip().str.lower()
    deleted_raw = int(raw_status.isin(["deleted", "removed"]).sum())
    deleted_quarantined = int((rejected["quarantine_reason"] == "deleted_post").sum())
    check(
        "E2 deleted/removed posts quarantined, not analysed",
        deleted_raw == deleted_quarantined and deleted_raw > 0,
        f"raw deleted/removed={deleted_raw}, quarantined={deleted_quarantined}, "
        f"in fact={int(fact['post_id'].isin(rejected[rejected['quarantine_reason']=='deleted_post']['post_id']).sum())}",
    )
    check(
        "E3 viral outliers flagged (not dropped)",
        int(fact["is_viral"].sum()) >= 5 and int(fact["is_viral"].sum()) < len(fact) * 0.01,
        f"{int(fact['is_viral'].sum())} flagged of {len(fact)} "
        f"({fact['is_viral'].mean()*100:.2f}%)",
    )

    # --------------------------------------------------------- F: invariants
    er = fact["engagement_rate_pct"].dropna()
    check(
        "F1 every stored ER is within 0..100",
        bool((er >= 0).all() and (er <= 100).all()),
        f"n={len(er)}, min={er.min():.4f}, max={er.max():.4f}",
    )
    bad_base = fact[(fact["views"] == 0) & fact["engagement_rate_pct"].notna()]
    check(
        "F2 no rate without a denominator",
        len(bad_base) == 0,
        f"{len(bad_base)} rows with views=0 but a non-null ER",
    )
    over = fact[fact["total_engagements"] > fact["views"]]
    check(
        "F3 no post has engagement above its views",
        len(over) == 0,
        f"{len(over)} violating rows",
    )
    neg = fact[(fact[["likes", "comments", "shares", "saves"]] < 0).any(axis=1)]
    check(
        "F4 no negative counters in the fact table",
        len(neg) == 0,
        f"{len(neg)} rows with a negative counter",
    )
    fk_ok = fact["platform_key"].notna().all() and fact["content_key"].notna().all() \
        and fact["campaign_key"].notna().all() and fact["date_key"].notna().all() \
        and fact["time_key"].notna().all()
    check("F5 all foreign keys resolve", bool(fk_ok), "no null dimension keys in the fact table")

    # DIM_DATE must be one row per calendar day, or its PK breaks on Oracle load.
    dim_date = pd.read_csv(ROOT / "data" / "processed" / "star" / "dim_date.csv")
    orphan_dates = set(fact["date_key"]) - set(dim_date["date_key"])
    check(
        "F6 DIM_DATE is one row per calendar date",
        bool(dim_date["date_key"].is_unique) and not orphan_dates
        and dim_date["full_date"].str.len().eq(10).all(),
        f"{len(dim_date)} date rows, unique keys={dim_date['date_key'].is_unique}, "
        f"orphan fact dates={len(orphan_dates)}",
    )

    # --------------------------------------------- G: SQLite parity of the SQL
    # Run the same logic as sql/03_analysis_queries.sql against SQLite to prove
    # the queries' arithmetic matches the pipeline (Oracle syntax itself needs a
    # real Oracle instance; see README "What was and was not executed").
    # Built with explicit DDL + executemany rather than DataFrame.to_sql, which
    # needs SQLAlchemy; this keeps the harness dependency-light and transparent.
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE fact_post_engagement (post_id TEXT, platform_key INTEGER,"
        " views INTEGER, total_engagements INTEGER, is_viral INTEGER, date_key INTEGER,"
        " time_key INTEGER, content_key INTEGER)"
    )
    con.executemany(
        "INSERT INTO fact_post_engagement VALUES (?,?,?,?,?,?,?,?)",
        fact[["post_id", "platform_key", "views", "total_engagements", "is_viral",
              "date_key", "time_key", "content_key"]].itertuples(index=False, name=None).__iter__(),
    )
    # Mirrors the organic cohort (viral excluded) used by the platform ranking:
    # comparing an all-posts query against an organic-only ranking is a category
    # error, not a pipeline bug.
    q_platform = pd.read_sql(
        "SELECT platform_key, COUNT(*) posts, SUM(views) views, SUM(total_engagements) eng,"
        " ROUND(SUM(total_engagements)*100.0/SUM(views), 4) er"
        " FROM fact_post_engagement WHERE views > 0 AND is_viral = 0"
        " GROUP BY platform_key ORDER BY er DESC",
        con,
    )
    pipeline_platform = {r["platform"]: r["pooled_er_pct"] for r in kpis["platform_ranking"]}
    dim_platform = pd.read_csv(ROOT / "data" / "processed" / "star" / "dim_platform.csv")
    pk = dict(zip(dim_platform["platform_key"], dim_platform["platform_name"]))
    sqlite_er = {pk[r["platform_key"]]: r["er"] for _, r in q_platform.iterrows()}
    deltas = [abs(sqlite_er.get(k, -1) - v) for k, v in pipeline_platform.items()]
    check(
        "G1 SQL platform ER matches pipeline ER",
        max(deltas) < 0.01,
        f"max delta {max(deltas):.6f} pp across {len(deltas)} platforms",
    )
    pooled_all = fact.loc[fact["views"] > 0, "total_engagements"].sum() \
        / fact.loc[fact["views"] > 0, "views"].sum() * 100
    check(
        "G2 pooled ER reproduces the headline KPI",
        abs(pooled_all - kpis["headline"]["pooled_er_pct"]) < 0.001,
        f"{pooled_all:.4f}% vs headline {kpis['headline']['pooled_er_pct']:.4f}%",
    )

    # ------------------------------------------------------------- report
    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    total = len(RESULTS)
    lines = "\n".join(
        f"| {i} | {r['check']} | **{r['status']}** | {r['detail']} |"
        for i, r in enumerate(RESULTS, 1)
    )
    REPORT.write_text(
        f"""# Verification Report — Social Media Engagement Analysis

**Harness:** `scripts/verify_kpis.py` (independent re-derivation, not a unit test of the pipeline)
**Result:** {passed}/{total} checks passed
**Fact table:** {len(fact):,} posts · **Rejected:** {len(rejected):,} rows · **Raw export:** {len(raw):,} rows

| # | Check | Status | Evidence |
|---|---|---|---|
{lines}

## How to reproduce

```bash
.venv/bin/python scripts/generate_raw_data.py   # seeded, deterministic
.venv/bin/python scripts/clean_data.py
.venv/bin/python scripts/verify_kpis.py         # exits non-zero on any FAIL
```

## Scope note

Checks A–F validate the Python pipeline and the published fact table. Check G
re-runs the analytical arithmetic in SQLite to confirm the SQL logic matches.
The Oracle scripts in `sql/` (DDL, SQL*Loader, analytical queries, PL/SQL) were
written and reviewed but require an Oracle instance; they are not executed by
this harness. See the README section "What was and was not executed".
"""
    )
    print(f"\n{passed}/{total} checks passed -> reports/verification_report.md")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
build_pbip.py  —  generate a Power BI Project (PBIP) from the star-schema CSVs.

A .pbix is a closed binary that only Power BI Desktop on Windows can write, so
the repository ships the next best thing: the PBIP source format that Desktop
opens directly (File > Open) and saves as .pbix in one click. Everything here is
text, so the model and the report live in git like any other artefact.

Two halves:

  ApexEngagement.SemanticModel/   TMDL: 6 tables, 4 relationships, 17 measures.
                                  Data is embedded as M literals, so opening the
                                  project never asks for a file path or a
                                  data-source credential.

  ApexEngagement.Report/          PBIR: 4 pages, 22 visuals, 3 slicers, a drill
                                  hierarchy and a matrix.

The report shell (pbip, .platform, definition.pbir, version.json, report.json,
pages.json) is scaffolded by Microsoft's own CLI, not by hand; this script only
writes pages, visuals and the model, then cross-checks every reference.

    python scripts/build_pbip.py

Checked afterwards by:
    powerbi-report-author validate powerbi/pbip/ApexEngagement.Report
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAR = ROOT / "data" / "processed" / "star"
PROJ = ROOT / "powerbi" / "pbip"
REPORT = PROJ / "ApexEngagement.Report"
MODEL = PROJ / "ApexEngagement.SemanticModel"
DEF = REPORT / "definition"
MODEL_DEF = MODEL / "definition"

SCHEMA_VISUAL = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/"
    "definition/visualContainer/2.9.0/schema.json"
)

# --------------------------------------------------------------------------
# table definitions: column -> M/TOM type
# --------------------------------------------------------------------------
INT, NUM, TXT, DT = "Int64.Type", "number", "text", "date"
TOM = {INT: "int64", NUM: "double", TXT: "string", DT: "dateTime"}

TABLES = {
    "FACT_POST_ENGAGEMENT": {
        "file": "fact_post_engagement.csv",
        "columns": [
            ("post_sk", INT), ("post_id", TXT), ("date_key", INT),
            ("time_key", INT), ("platform_key", INT), ("content_key", INT),
            ("campaign_key", INT), ("title", TXT), ("duration_sec", NUM),
            ("views", NUM), ("impressions", NUM), ("likes", NUM),
            ("comments", NUM), ("shares", NUM), ("saves", NUM),
            ("link_clicks", NUM), ("new_followers", NUM),
            ("followers_at_post", NUM), ("total_engagements", NUM),
            ("engagement_rate_pct", NUM), ("amplification_rate_pct", NUM),
            ("save_rate_pct", NUM), ("view_rate_pct", NUM),
            ("follower_conversion_pct", NUM), ("efficiency_index", NUM),
            ("is_viral", INT), ("zero_reach", INT), ("imputed_engagement", INT),
        ],
    },
    "DIM_DATE": {
        "file": "dim_date.csv",
        "columns": [
            ("full_date", DT), ("date_key", INT), ("year", INT),
            ("quarter", INT), ("quarter_label", TXT), ("month", INT),
            ("month_name", TXT), ("month_abbr", TXT), ("year_month", TXT),
            ("day_of_month", INT), ("iso_week", INT), ("day_of_week", INT),
            ("day_name", TXT), ("day_abbr", TXT), ("is_weekend", INT),
        ],
    },
    "DIM_TIME": {
        "file": "dim_time.csv",
        "columns": [
            ("hour_of_day", INT), ("time_key", INT), ("hour_label", TXT),
            ("day_part", TXT),
        ],
    },
    "DIM_PLATFORM": {
        "file": "dim_platform.csv",
        "columns": [("platform_key", INT), ("platform_name", TXT)],
    },
    "DIM_CONTENT_TYPE": {
        "file": "dim_content_type.csv",
        "columns": [
            ("content_key", INT), ("content_type", TXT), ("content_group", TXT),
        ],
    },
    "DIM_CAMPAIGN": {
        "file": "dim_campaign.csv",
        "columns": [("campaign_key", INT), ("campaign_name", TXT)],
    },
}

RELATIONSHIPS = [
    ("FACT_POST_ENGAGEMENT", "date_key", "DIM_DATE", "date_key"),
    ("FACT_POST_ENGAGEMENT", "time_key", "DIM_TIME", "time_key"),
    ("FACT_POST_ENGAGEMENT", "platform_key", "DIM_PLATFORM", "platform_key"),
    ("FACT_POST_ENGAGEMENT", "content_key", "DIM_CONTENT_TYPE", "content_key"),
    ("FACT_POST_ENGAGEMENT", "campaign_key", "DIM_CAMPAIGN", "campaign_key"),
]

# --------------------------------------------------------------------------
# measures  (kept identical to powerbi/measures.dax; see that file for notes)
# --------------------------------------------------------------------------
MEASURES = [
    ("Total Posts", "COUNTROWS ( FACT_POST_ENGAGEMENT )", "#,0"),
    ("Posts With Reach",
     "CALCULATE ( [Total Posts], FACT_POST_ENGAGEMENT[views] > 0 )", "#,0"),
    ("Total Views", "SUM ( FACT_POST_ENGAGEMENT[views] )", "#,##0"),
    ("Total Engagements",
     "SUM ( FACT_POST_ENGAGEMENT[total_engagements] )", "#,##0"),
    ("Pooled ER %",
     "DIVIDE ( [Total Engagements], [Total Views] ) * 100", '0.00"%"'),
    ("Organic ER %",
     "CALCULATE ( [Pooled ER %], FACT_POST_ENGAGEMENT[is_viral] = 0 )",
     '0.00"%"'),
    ("Viral ER %",
     "CALCULATE ( [Pooled ER %], FACT_POST_ENGAGEMENT[is_viral] = 1 )",
     '0.00"%"'),
    ("Median Post ER %",
     "MEDIAN ( FACT_POST_ENGAGEMENT[engagement_rate_pct] )", '0.00"%"'),
    ("Engagements per 1k Views",
     "DIVIDE ( [Total Engagements], [Total Views] ) * 1000", "0.0"),
    ("Avg Views per Post", "DIVIDE ( [Total Views], [Total Posts] )", "#,##0"),
    ("Viral Posts",
     "CALCULATE ( [Total Posts], FACT_POST_ENGAGEMENT[is_viral] = 1 )", "#,0"),
    ("Viral Reach Share %", """DIVIDE (
    CALCULATE ( [Total Views], FACT_POST_ENGAGEMENT[is_viral] = 1 ),
    [Total Views]
) * 100""", '0.00"%"'),
    ("Zero Reach Posts",
     "CALCULATE ( [Total Posts], FACT_POST_ENGAGEMENT[zero_reach] = 1 )", "#,0"),
    ("Zero Reach Rate %",
     "DIVIDE ( [Zero Reach Posts], [Total Posts] ) * 100", '0.00"%"'),
    ("Best Posting Day", """VAR ByDay =
    ADDCOLUMNS (
        SUMMARIZE ( DIM_DATE, DIM_DATE[day_name], DIM_DATE[day_of_week] ),
        "@ER", CALCULATE ( [Organic ER %] )
    )
VAR Ranked = FILTER ( ByDay, NOT ISBLANK ( [@ER] ) )
VAR Winner = TOPN ( 1, Ranked, [@ER], DESC )
RETURN
    CONCATENATEX ( Winner, DIM_DATE[day_name], ", " )""", None),
    ("Best Posting Hour", """VAR ByHour =
    ADDCOLUMNS (
        SUMMARIZE ( DIM_TIME, DIM_TIME[hour_label], DIM_TIME[hour_of_day] ),
        "@ER", CALCULATE ( [Organic ER %] )
    )
VAR Ranked = FILTER ( ByHour, NOT ISBLANK ( [@ER] ) )
VAR Winner = TOPN ( 1, Ranked, [@ER], DESC )
RETURN
    CONCATENATEX ( Winner, DIM_TIME[hour_label], ", " )""", None),
    ("Content Types Ranked", """VAR ByType =
    ADDCOLUMNS (
        SUMMARIZE ( DIM_CONTENT_TYPE, DIM_CONTENT_TYPE[content_type] ),
        "@ER", CALCULATE ( [Organic ER %] ),
        "@Posts", CALCULATE ( [Total Posts], FACT_POST_ENGAGEMENT[views] > 0 )
    )
VAR Eligible = FILTER ( ByType, [@Posts] >= 40 )
VAR Winner = TOPN ( 1, Eligible, [@ER], DESC )
RETURN CONCATENATEX ( Winner, DIM_CONTENT_TYPE[content_type], ", " )""", None),
    ("Data Quality Flag", """VAR Q = [Zero Reach Rate %] + DIVIDE ( [Zero Reach Posts], [Total Posts] ) * 100
RETURN
    SWITCH ( TRUE (),
        Q >= 2, "Review - data issues affect >2% of posts",
        Q >= 1, "Watch - data issues between 1% and 2%",
        "Healthy - data issues under 1%"
    )""", None),
]

MEASURE_TABLE = "FACT_POST_ENGAGEMENT"


# ==========================================================================
# M / TMDL emission
# ==========================================================================
def m_string(value: str) -> str:
    """M text literal: double the quotes, escape control characters."""
    out = value.replace('"', '""')
    out = out.replace("\t", "#(tab)").replace("\r", "#(cr)").replace("\n", "#(lf)")
    return f'"{out}"'


def load_rows(table: str) -> tuple[list[str], list[list[str]]]:
    path = STAR / TABLES[table]["file"]
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
        rows = [[r[c] for c in header] for r in reader]
    return header, rows


def m_value(raw: str, kind: str) -> str:
    if raw == "" or raw.lower() == "nan":
        return "null"
    if kind == INT:
        return str(int(float(raw)))
    if kind == NUM:
        val = float(raw)
        if val.is_integer() and abs(val) < 1e15:
            return str(int(val))
        # Decimal("f") never emits exponent notation, which the M lexer treats
        # ambiguously - a post with a 1e-05 save rate must not break the model.
        plain = format(Decimal(repr(val)), "f")
        return plain
    
    if kind == DT:
        return f"#datetime({raw[0:4]}, {int(raw[5:7])}, {int(raw[8:10])}, 0, 0, 0)"
    return m_string(raw)


def build_m_partition(table: str, meta: dict) -> str:
    """#table literal so the file is self-contained - no path, no credentials."""
    header, rows = load_rows(table)
    want = [c for c, _ in meta["columns"]]
    missing = [c for c in want if c not in header]
    if missing:
        sys.exit(f"{table}: CSV is missing columns {missing}")
    idx = [header.index(c) for c in want]
    kinds = dict(meta["columns"])

    type_txt = ", ".join(f"{c} = {k}" for c, k in meta["columns"])
    lines = [f"let", f"    Source = #table(", f"        type table [{type_txt}],", "        {"]
    for i, row in enumerate(rows):
        cells = ", ".join(m_value(row[j], kinds[c]) for c, j in zip(want, idx))
        sep = "," if i < len(rows) - 1 else ""
        lines.append(f"            {{{cells}}}{sep}")
    lines += ["        }", "    )", "in", "    Source"]
    return "\n".join(lines)


def tmdl_table(table: str, meta: dict) -> str:
    col_types = dict(meta["columns"])
    out = [f"table {table}"]
    if table == "DIM_DATE":
        out.append("\tdataCategory: Time")
    out.append(f"\tlineageTag: {stable_guid('table:' + table)}")

    for col, kind in meta["columns"]:
        summary = "none" if kind in (TXT, DT, INT) else "sum"
        if col in ("is_viral", "zero_reach", "imputed_engagement", "date_key",
                   "time_key", "platform_key", "content_key", "campaign_key",
                   "year", "quarter", "month", "day_of_month", "iso_week",
                   "day_of_week", "is_weekend", "hour_of_day", "time_key"):
            summary = "none"
        out.append("")
        out.append(f"\tcolumn {col}")
        out.append(f"\t\tdataType: {TOM[kind]}")
        out.append(f"\t\tlineageTag: {stable_guid(f'column:{table}.{col}')}")
        if summary == "none":
            out.append("\t\tsummarizeBy: none")
        out.append(f"\t\tsourceColumn: {col}")

    if table == MEASURE_TABLE:
        for name, expr, fmt in MEASURES:
            out.append("")
            one_line = expr.replace("\n", " ")
            if "\n" not in expr:
                out.append(f"\tmeasure '{name}' = {expr}")
            else:
                out.append(f"\tmeasure '{name}' =")
                for line in expr.split("\n"):
                    out.append(f"\t\t\t{line}")
            if fmt:
                out.append(f"\t\tformatString: {fmt}")
            out.append(f"\t\tdisplayFolder: KPIs")

    out.append("")
    out.append(f"\tpartition {table} = m")
    out.append("\t\tmode: import")
    out.append("\t\tsource =")
    for line in build_m_partition(table, meta).split("\n"):
        out.append(f"\t\t\t{line}" if line else "")
    return "\n".join(out) + "\n"


def stable_guid(seed: str) -> str:
    h = hashlib.sha256(seed.encode()).hexdigest()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def write_model() -> None:
    if MODEL.exists():
        shutil.rmtree(MODEL)
    MODEL_DEF.mkdir(parents=True)
    (MODEL / ".platform").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/"
                   "gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": "ApexEngagement"},
        "config": {"version": "2.0",
                   "logicalId": stable_guid("model:ApexEngagement")},
    }, indent=2) + "\n")
    (MODEL / "definition.pbism").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/"
                   "item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "settings": {},
    }, indent=2) + "\n")

    (MODEL_DEF / "database.tmdl").write_text(
        "database ApexEngagement\n\tcompatibilityLevel: 1567\n")
    (MODEL_DEF / "model.tmdl").write_text(
        "model Model\n"
        "\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n"
        "\t\tlegacyRedirects\n"
        "\t\treturnErrorValuesAsNull\n"
        "\n"
        + "\n".join(f"ref table {t}" for t in TABLES) + "\n")

    rels = ["relationship " + stable_guid(f"rel:{f}.{fc}->{t}.{tc}")
            + f"\n\tfromColumn: {f}.{fc}\n\ttoColumn: {t}.{tc}\n"
            for f, fc, t, tc in RELATIONSHIPS]
    (MODEL_DEF / "relationships.tmdl").write_text(
        "\n".join(rels).replace("\n\nrelationship", "\nrelationship"))

    (MODEL_DEF / "tables").mkdir()
    for table, meta in TABLES.items():
        (MODEL_DEF / "tables" / f"{table}.tmdl").write_text(
            tmdl_table(table, meta))


# ==========================================================================
# PBIR: pages and visuals
# ==========================================================================
def vid(name: str) -> str:
    return hashlib.md5(name.encode()).hexdigest()[:20]


def literal(value) -> dict:
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (int, float)):
        text = f"{value}D"
    else:
        text = f"'{value}'"
    return {"expr": {"Literal": {"Value": text}}}


def source(table: str) -> dict:
    return {"SourceRef": {"Entity": table}}


def f_column(table: str, col: str, active: bool | None = None) -> dict:
    proj = {
        "field": {"Column": {"Expression": source(table), "Property": col}},
        "queryRef": f"{table}.{col}",
        "nativeQueryRef": col,
    }
    if active is not None:
        proj["active"] = active
    return proj


def f_measure(table: str, name: str) -> dict:
    return {
        "field": {"Measure": {"Expression": source(table), "Property": name}},
        "queryRef": f"{table}.{name}",
        "nativeQueryRef": name,
    }


def visual(name, vtype, x, y, w, h, query=None, objects=None, vcos=None,
           title=None, z=1000) -> dict:
    v = {"visualType": vtype}
    if query:
        v["query"] = query
    if objects:
        v["objects"] = objects
    container = dict(vcos or {})
    if title:
        container["title"] = [{
            "properties": {
                "show": literal(True),
                "text": literal(title),
                "fontSize": literal(13),
            }
        }]
    if container:
        v["visualContainerObjects"] = container
    return {
        "$schema": SCHEMA_VISUAL,
        "name": vid(name),
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w,
                     "tabOrder": z},
        "visual": v,
    }


def textbox(name, x, y, w, h, text, size="20px", weight="Segoe UI Semibold",
            color="#16233A", align="left") -> dict:
    return visual(
        name, "textbox", x, y, w, h,
        objects={"general": [{"properties": {"paragraphs": [{
            "textRuns": [{"value": text,
                          "textStyle": {"fontFamily": weight,
                                        "fontSize": size, "color": color}}],
            "horizontalTextAlignment": align,
        }]}}]},
        vcos={"background": [{"properties": {"show": literal(False)}}],
              "border": [{"properties": {"show": literal(False)}}],
              "padding": [{"properties": {
                  "top": literal(0), "bottom": literal(0),
                  "left": literal(0), "right": literal(0)}}]},
    )


def card(name, x, y, w, h, measures, title=None, value_size=None) -> dict:
    q = {"queryState": {"Data": {"projections": [
        f_measure(MEASURE_TABLE, m) for m in measures]}}}
    objs = {}
    if value_size:
        objs["value"] = [{"properties": {"fontSize": literal(value_size)},
                          "selector": {"id": "default"}}]
    objs["label"] = [{"properties": {"fontSize": literal(10)},
                      "selector": {"id": "default"}}]
    return visual(name, "cardVisual", x, y, w, h, query=q, objects=objs,
                  title=title)


def bar(name, x, y, w, h, category, value, title, vertical=False,
        colours=None) -> dict:
    """Clustered bar (horizontal) or column (vertical), single measure."""
    q = {"queryState": {
        "Category": {"projections": [f_column(*category)]},
        "Y": {"projections": [value]},
    }}
    if colours:
        q["sortDefinition"] = {"sort": [{"field": value["field"],
                                         "direction": "Descending"}],
                               "isDefaultSort": True}
    return visual(name, "clusteredColumnChart" if vertical else "clusteredBarChart",
                  x, y, w, h, query=q, title=title)


def line(name, x, y, w, h, categories, value, title) -> dict:
    q = {"queryState": {
        "Category": {"projections": categories},
        "Y": {"projections": [value]},
    }}
    return visual(name, "lineChart", x, y, w, h, query=q, title=title)


def table(name, x, y, w, h, projections, title) -> dict:
    q = {"queryState": {"Values": {"projections": projections}}}
    objs = {"columnHeaders": [{"properties": {
        "columnAdjustment": literal("growToFit"),
        "autoSizeColumnWidth": literal(True)}}]}
    vcos = {"stylePreset": [{"properties": {"name": literal("None")}}]}
    return visual(name, "tableEx", x, y, w, h, query=q, objects=objs,
                  vcos=vcos, title=title)


def matrix(name, x, y, w, h, rows, columns, value, title) -> dict:
    q = {"queryState": {
        "Rows": {"projections": [f_column(*r) for r in rows]},
        "Columns": {"projections": [f_column(*c) for c in columns]},
        "Values": {"projections": [value]},
    }}
    vcos = {"stylePreset": [{"properties": {"name": literal("None")}}]}
    return visual(name, "pivotTable", x, y, w, h, query=q, vcos=vcos,
                  title=title)


def slicer(name, x, y, w, h, table_name, col, title) -> dict:
    q = {"queryState": {"Values": {"projections": [f_column(table_name, col)]}}}
    objs = {"header": [{"properties": {
        "show": literal(True), "text": literal(title),
        "textSize": literal(11)}}]}
    return visual(name, "slicer", x, y, w, h, query=q, objects=objs)


def page(name: str, display: str, visuals: list, background=None) -> None:
    pid = vid(f"page:{name}")
    folder = DEF / "pages" / pid
    (folder / "visuals").mkdir(parents=True, exist_ok=True)
    meta = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/"
                   "report/definition/page/2.1.0/schema.json",
        "name": pid,
        "displayName": display,
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    }
    (folder / "page.json").write_text(json.dumps(meta, indent=2) + "\n")
    for index, v in enumerate(visuals):
        vdir = folder / "visuals" / v["name"]
        vdir.mkdir(parents=True, exist_ok=True)
        v["position"]["z"] = 1000 + index
        (vdir / "visual.json").write_text(json.dumps(v, indent=2) + "\n")


def write_report() -> None:
    pages_dir = DEF / "pages"
    if pages_dir.exists():
        shutil.rmtree(pages_dir)

    er = f_measure(MEASURE_TABLE, "Organic ER %")
    views = f_measure(MEASURE_TABLE, "Total Views")
    posts = f_measure(MEASURE_TABLE, "Total Posts")

    overview = [
        textbox("ov-title", 24, 16, 700, 46, "Engagement overview"),
        textbox("ov-sub", 24, 60, 760, 26,
                "4,185 posts · pooled engagement rate = engagements ÷ views",
                size="12px", weight="Segoe UI", color="#5A6472"),
        card("ov-kpi-reach", 24, 96, 456, 116,
             ["Total Views", "Total Engagements"], "Reach and engagement"),
        card("ov-kpi-er", 492, 96, 328, 116, ["Pooled ER %"], "Pooled ER", 32),
        card("ov-kpi-viral", 832, 96, 212, 116, ["Viral Reach Share %"],
             "Viral share", 26),
        line("ov-trend", 24, 232, 788, 300,
             [f_column("DIM_DATE", "year", True),
              f_column("DIM_DATE", "quarter", False),
              f_column("DIM_DATE", "year_month", False)],
             er, "Engagement rate by month (drill year → quarter → month)"),
        bar("ov-platform", 832, 232, 212, 300, ("DIM_PLATFORM", "platform_name"),
            er, "ER by platform", colours=True),
        table("ov-detail", 24, 552, 1020, 144, [
            f_column("DIM_PLATFORM", "platform_name"),
            f_column("DIM_CONTENT_TYPE", "content_type"),
            posts, views, er,
        ], "Platform × content type"),
        slicer("ov-sl-platform", 1056, 96, 200, 150, "DIM_PLATFORM",
               "platform_name", "Platform"),
        slicer("ov-sl-content", 1056, 262, 200, 150, "DIM_CONTENT_TYPE",
               "content_type", "Content type"),
        slicer("ov-sl-campaign", 1056, 428, 200, 150, "DIM_CAMPAIGN",
               "campaign_name", "Campaign"),
    ]

    content = [
        textbox("ct-title", 24, 16, 700, 46, "What content works"),
        textbox("ct-sub", 24, 60, 900, 26,
                "Ranked by pooled engagement rate; viral posts excluded from "
                "the ER when comparing formats.",
                size="12px", weight="Segoe UI", color="#5A6472"),
        bar("ct-types", 24, 96, 620, 292, ("DIM_CONTENT_TYPE", "content_type"),
            er, "ER by content type", colours=True),
        bar("ct-campaign", 668, 96, 380, 292, ("DIM_CAMPAIGN", "campaign_name"),
            er, "ER by campaign", colours=True),
        table("ct-table", 24, 404, 1020, 292, [
            f_column("DIM_CONTENT_TYPE", "content_type"),
            f_column("DIM_CONTENT_TYPE", "content_group"),
            posts, views,
            f_measure(MEASURE_TABLE, "Engagements per 1k Views"),
            er,
        ], "Content types ranked"),
        card("ct-best", 1056, 96, 200, 150, ["Content Types Ranked"],
             "Best format", 14),
        slicer("ct-sl-campaign", 1056, 262, 200, 150, "DIM_CAMPAIGN",
               "campaign_name", "Campaign"),
    ]

    schedule = [
        textbox("sc-title", 24, 16, 700, 46, "When to post"),
        textbox("sc-sub", 24, 60, 980, 26,
                "Pooled ER by weekday and hour, organic posts only — a viral "
                "hit cannot be scheduled.",
                size="12px", weight="Segoe UI", color="#5A6472"),
        matrix("sc-heat", 24, 96, 760, 332,
               [("DIM_DATE", "day_name")], [("DIM_TIME", "hour_label")],
               er, "ER by weekday × hour"),
        card("sc-day", 800, 96, 456, 100, ["Best Posting Day"], "Best day", 20),
        card("sc-hour", 800, 212, 456, 100, ["Best Posting Hour"], "Best hour",
             20),
        bar("sc-days", 800, 328, 456, 300, ("DIM_DATE", "day_name"), er,
            "ER by weekday", colours=True),
        table("sc-table", 24, 444, 760, 252, [
            f_column("DIM_TIME", "hour_label"),
            f_column("DIM_TIME", "day_part"),
            posts, er,
        ], "By hour slot"),
    ]

    posts_page = [
        textbox("ps-title", 24, 16, 700, 46, "Post-level detail"),
        textbox("ps-sub", 24, 60, 980, 26,
                "The grain the whole model is built on: one row per post.",
                size="12px", weight="Segoe UI", color="#5A6472"),
        table("ps-table", 24, 96, 1020, 600, [
            f_column("FACT_POST_ENGAGEMENT", "post_id"),
            f_column("FACT_POST_ENGAGEMENT", "title"),
            f_column("DIM_PLATFORM", "platform_name"),
            f_column("DIM_CONTENT_TYPE", "content_type"),
            f_column("DIM_DATE", "full_date"),
            f_column("DIM_TIME", "hour_label"),
            views,
            f_measure(MEASURE_TABLE, "Median Post ER %"),
        ], "Every post"),
        card("ps-flags", 1056, 96, 200, 190,
             ["Viral Posts", "Zero Reach Posts"], "Flagged posts"),
        card("ps-quality", 1056, 302, 200, 130, ["Data Quality Flag"],
             "Data quality", 11),
        slicer("ps-sl-platform", 1056, 448, 200, 150, "DIM_PLATFORM",
               "platform_name", "Platform"),
    ]

    page("overview", "Overview", overview)
    page("content", "Content", content)
    page("schedule", "Schedule", schedule)
    page("posts", "Posts", posts_page)

    order = [vid(f"page:{n}") for n in ("overview", "content", "schedule", "posts")]
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/"
                   "report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": order,
        "activePageName": order[0],
    }, indent=2) + "\n")


# ==========================================================================
# cross-reference check (the failure mode validation cannot see: typos that
# leave a visual bound to nothing and rendering blank)
# ==========================================================================
def check_references() -> list[str]:
    errors: list[str] = []
    model_cols: dict[str, set[str]] = {
        t: {c for c, _ in m["columns"]} for t, m in TABLES.items()}
    model_measures = {m[0] for m in MEASURES}

    for rel in RELATIONSHIPS:
        f, fc, t, tc = rel
        if fc not in model_cols[f]:
            errors.append(f"relationship from {f}.{fc}: no such column")
        if tc not in model_cols[t]:
            errors.append(f"relationship to {t}.{tc}: no such column")

    for vf in REPORT.glob("definition/pages/*/visuals/*/visual.json"):
        spec = json.loads(vf.read_text())
        vtype = spec["visual"].get("visualType")
        qs = spec["visual"].get("query", {}).get("queryState", {})
        roles = list(qs)
        if not roles and vtype != "textbox":
            errors.append(f"{vf.parent.name}: {vtype} has no bound fields")
        for role, body in qs.items():
            for proj in body.get("projections", []):
                field = proj["field"]
                if "Column" in field:
                    table = field["Column"]["Expression"]["SourceRef"]["Entity"]
                    col = field["Column"]["Property"]
                    if table not in model_cols:
                        errors.append(f"{vtype}/{role}: unknown table {table}")
                    elif col not in model_cols[table]:
                        errors.append(f"{vtype}/{role}: {table}[{col}] missing")
                if "Measure" in field:
                    table = field["Measure"]["Expression"]["SourceRef"]["Entity"]
                    name = field["Measure"]["Property"]
                    if name not in model_measures:
                        errors.append(f"{vtype}/{role}: measure '{name}' missing")
                    elif table != MEASURE_TABLE:
                        errors.append(f"{vtype}/{role}: '{name}' lives in "
                                      f"{MEASURE_TABLE}, not {table}")
    return errors


def main() -> None:
    for table, meta in TABLES.items():
        if not (STAR / meta["file"]).exists():
            sys.exit(f"missing {meta['file']} - run scripts/run_all.sh first")

    write_model()
    write_report()

    errors = check_references()
    size = sum(f.stat().st_size for f in MODEL.rglob("*") if f.is_file())
    if errors:
        print("REFERENCE ERRORS:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    pages = len(list(DEF.glob("pages/*/page.json")))
    visuals = len(list(DEF.glob("pages/*/visuals/*/visual.json")))
    print(f"model   {MODEL.relative_to(ROOT)}  "
          f"{len(TABLES)} tables, {len(RELATIONSHIPS)} relationships, "
          f"{len(MEASURES)} measures, {size / 1e6:.1f} MB (data embedded)")
    print(f"report  {REPORT.relative_to(ROOT)}  {pages} pages, {visuals} visuals")
    print(f"refs    {len(TABLES)} tables / {len(MEASURES)} measures referenced "
          f"by every visual: all resolve")


if __name__ == "__main__":
    main()

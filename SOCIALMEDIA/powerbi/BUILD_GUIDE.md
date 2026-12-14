# Power BI Build Guide — Social Media Engagement Analysis

**The report already exists: open [`pbip/ApexEngagement.pbip`](pbip/README.md)**
in Power BI Desktop, refresh, and save as `.pbix`. That project carries the model,
the 18 measures and all four pages, with the data embedded.

This guide is the fallback and the explanation. It rebuilds the same model by hand
— from the CSVs or from Oracle — and documents what each page is for, which is
what you want if you would rather assemble it yourself or extend it. (A `.pbix`
is a binary only Power BI Desktop on Windows can write, so the binary is the one
thing not in this repository; the PBIP it comes from is.)

| Asset | Path | Purpose |
|---|---|---|
| **Power BI project** | `powerbi/pbip/` | model + report, ready to open and save as `.pbix` |
| Import-ready star schema | `data/processed/star/*.csv` | 5 dimensions + 1 fact, typed and clean |
| Measure library | `powerbi/measures.dax` | 53 measures, paste-and-go (the PBIP ships 18 of them) |
| Report theme | `powerbi/theme.json` | colours, card/table/text formatting |
| Visual specification | this file, §5 | exact pages, fields and interactions |
| Working reference dashboard | `dashboard/index.html` | the same analysis, interactive, to compare against |

---

## 1. Load the model

**Option A — CSV (recommended, no Oracle needed)**

1. `Get Data → Text/CSV`, one file at a time, **Transform Data** first:
   - `dim_date.csv`: set `full_date` to **Date** type.
   - `dim_time.csv`, `dim_platform.csv`, `dim_content_type.csv`, `dim_campaign.csv`:
     set key columns to **Whole Number**, name columns to **Text**.
   - `fact_post_engagement.csv`: `post_sk`, `date_key`, `time_key`, `platform_key`,
     `content_key`, `campaign_key` → Whole Number; all counters and rates → Decimal Number;
     `is_viral`, `zero_reach`, `imputed_engagement` → Whole Number.
2. **Close & Apply**.

**Option B — Oracle directly**

`Get Data → Oracle database` (needs the Oracle client / ODBC driver), then import
`FACT_POST_ENGAGEMENT` and the five `DIM_*` tables. Use **Import**, not DirectQuery:
4,185 fact rows refresh in seconds and Import gives the full DAX time-intelligence
that DirectQuery would not.

---

## 2. Build the relationships (Model view)

| From | To | Cardinality | Direction |
|---|---|---|---|
| `FACT_POST_ENGAGEMENT[date_key]` | `DIM_DATE[date_key]` | many → one | single |
| `FACT_POST_ENGAGEMENT[time_key]` | `DIM_TIME[time_key]` | many → one | single |
| `FACT_POST_ENGAGEMENT[platform_key]` | `DIM_PLATFORM[platform_key]` | many → one | single |
| `FACT_POST_ENGAGEMENT[content_key]` | `DIM_CONTENT_TYPE[content_key]` | many → one | single |
| `FACT_POST_ENGAGEMENT[campaign_key]` | `DIM_CAMPAIGN[campaign_key]` | many → one | single |

Then:

1. Right-click `DIM_DATE` → **Mark as date table** → `full_date`.
2. In `DIM_DATE`, create the hierarchy **Year → Quarter → Month → Day**
   (`year`, `quarter_label`, `month_abbr`, `full_date`).
3. Hide every `*_key` column plus `post_sk` from **Report view**.
4. Add a calculated column to the fact for the cohort slicer:
   ```dax
   Cohort = IF ( FACT_POST_ENGAGEMENT[is_viral] = 1, "Viral outlier",
              IF ( FACT_POST_ENGAGEMENT[zero_reach] = 1, "Zero reach", "Organic" ) )
   ```
5. Sort `DIM_TIME[hour_label]` by `hour_of_day`, and `DIM_DATE[month_abbr]` by `month`.
6. Format: ER measures → **Percentage, 2 decimals** *without* multiplying by 100
   (the measures already return percent points), view/share counters → **Whole Number**
   with thousands separator.

---

## 3. Add the measures

Open `powerbi/measures.dax`, copy each block into **Modeling → New measure** (or
paste the whole file into the DAX editor in Tabular Editor / DAX Studio if you use them).
The critical ones for the acceptance criteria are:

- `Pooled ER %` — the KPI the whole project defines.
- `Organic ER %` — the schedule-safe version.
- `Best Posting Day`, `Best Posting Hour` — return a card-ready text value.
- `Best Day Uplift pp` — turns "Sunday is best" into a number.
- `Viral Reach Share %`, `Viral Reach Concentration`.
- `Median Post ER %` — the skew check next to pooled ER.
- `Data Quality Flag` — a red/amber/green card fed by zero-reach and imputed rates.

---

## 4. Apply the theme

**View → Themes → Browse for themes** → `powerbi/theme.json`. This sets the
palette, removes visual headers, gives cards and tables the 10px border radius, and
styles the page background.

---

## 5. Report pages, field wells and interactions

### Page 1 — Executive Overview

| Visual | Type | Fields |
|---|---|---|
| KPI cards (6) | Card | `Total Posts`, `Total Views`, `Total Engagements`, `Pooled ER %`, `Median Post ER %`, `Viral Reach Share %` |
| Engagement trend | Line chart | X `DIM_DATE[year_month]`, Y `Organic ER %`; secondary line `Views MoM Change %` on a second axis |
| Platform scorecard | Clustered bar | Y `DIM_PLATFORM[platform_name]`, X `Pooled ER %`; tooltip `Total Views`, `Total Posts` |
| Best window cards | Card | `Best Posting Day`, `Best Posting Hour`, `Best Day Uplift pp` |
| Slicers | Slicer | `DIM_PLATFORM[platform_name]`, `DIM_CONTENT_TYPE[content_type]`, `DIM_DATE[year]`, `Cohort` |

Page-level filter: `FACT_POST_ENGAGEMENT[views] > 0` on the rate visuals only
(the volume cards keep zero-reach posts). Do this with a page-level filter on the
visuals, not the whole page, so the volume/zero-reach cards stay honest.

### Page 2 — Content Performance

| Visual | Fields |
|---|---|
| Ranked bar | `DIM_CONTENT_TYPE[content_type]` × `Organic ER %`, sorted desc |
| Matrix | Rows `content_type`, Columns `platform_name`, Values `Organic ER %` |
| Scatter | X `Total Views` (log axis), Y `Pooled ER %`, Details `post_id`, Size `Total Engagements` |
| Table | `content_type`, `Total Posts`, `Total Views`, `Pooled ER %`, `Median Post ER %`, `Avg Efficiency Index` |

Apply a visual-level filter `Total Posts >= 40` (via a measure or a Top N filter) so
a three-post type cannot top the chart.

### Page 3 — Posting Schedule

| Visual | Fields |
|---|---|
| Matrix heatmap | Rows `DIM_DATE[day_name]`, Columns `DIM_TIME[hour_label]`, Values `Organic ER %`, conditional formatting: 3-colour scale, blank for slots under 5 posts |
| Column chart | `hour_label` × `Organic ER %` with a constant line at the overall organic rate |
| Bar chart | `day_name` × `Organic ER %` |
| Card | `Best Posting Day`, `Best Posting Hour` |

Add a page filter `is_viral = 0` and a text box: *"Viral posts excluded — no one can
schedule a 68× hit."*

### Page 4 — Post Explorer (drill-through target)

| Visual | Fields |
|---|---|
| Table | `post_id`, `title`, `platform_name`, `content_type`, `full_date`, `hour_label`, `views`, `total_engagements`, `engagement_rate_pct`, `efficiency_index`, `Cohort` |
| Card | `Pooled ER %`, `Median Post ER %` |

Configure **drill-through** on `FACT_POST_ENGAGEMENT[post_id]` from the scatter and
the tables on pages 2–3, so clicking any point opens that post's full record.
This is the "drill-down" the brief asks for, at post grain.

### Page 5 — Data Quality

| Visual | Fields |
|---|---|
| Cards | `Zero Reach Posts`, `Zero Reach Rate %`, `Imputed Counter Posts`, `Data Quality Flag` |
| Bar | `platform_name` × `Zero Reach Posts` |
| Table | `post_id`, `platform_name`, `views`, `engagement_rate_pct`, `is_viral`, `imputed_engagement` for the flagged cohort |

---

## 6. Slicers and cross-filtering checklist

- [ ] Platform slicer filters every visual on every page (default: all platforms).
- [ ] Content-type slicer is a **multi-select dropdown**, not a list, to save space.
- [ ] Year slicer uses the `DIM_DATE` hierarchy so drill-down works inside date visuals.
- [ ] `Cohort` slicer offers Organic / Viral outlier / Zero reach.
- [ ] Slicers synced across pages 1–3 (**View → Sync slicers**), page 4–5 independent.
- [ ] `DIM_PLATFORM` bar click cross-filters the content matrix (default behaviour).
- [ ] Drill-through from Post Explorer returns to the source page with a back button.

---

## 7. Publish and refresh

1. Save as `social-media-engagement.pbix` in this folder. (If you opened
   `pbip/ApexEngagement.pbip` instead of building by hand, this is the only step
   left — **File → Save As**.)
2. **File → Options → Current file → Privacy** → set "Ignore" for the CSV privacy
   levels so the refresh does not prompt in the service.
3. Publish to a workspace; schedule refresh only if using the Oracle (Option B)
   connection — the CSV path is a local file and will not refresh in the service.
4. Export a PDF or the four page screenshots into `reports/` for the submission pack.
5. The demo video script (`docs/04_demo_video_script.md`) tells you which page to
   show at which timestamp.

---

## 8. Definition parity — do not re-invent the KPI in DAX

`engagement_rate_pct`, `efficiency_index`, `is_viral` and the other derived columns
arrive pre-computed from Python. The DAX measures aggregate them; they do not
re-derive them. That is deliberate: the verification harness (`scripts/verify_kpis.py`)
proves the Python values, and the Oracle views and DAX both consume the same
columns, so all three layers cannot drift apart.

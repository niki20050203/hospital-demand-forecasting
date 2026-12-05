"""Builds the Word project report, the 2-page planning memo and the submission description from outputs/results.json."""
import json
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path.cwd()
OUT = ROOT / "outputs"
CH = OUT / "charts"
R = json.load(open(OUT / "results.json"))
nice = lambda s: s.replace("_", " ")
fmt = lambda x: f"{x:,.0f}"


# ---------- helpers ----------
def base_doc(margin=0.9, size=10.5):
    d = Document()
    for s in d.sections:
        s.left_margin = s.right_margin = Inches(margin)
        s.top_margin = s.bottom_margin = Inches(0.8)
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(size)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    st.paragraph_format.space_after = Pt(4)
    for n, sz in [("Heading 1", 14), ("Heading 2", 12)]:
        h = d.styles[n]; h.font.name = "Calibri"; h.font.size = Pt(sz); h.font.bold = True
        h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
        h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        h.paragraph_format.space_before = Pt(10); h.paragraph_format.space_after = Pt(3)
    return d


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def table(d, header, rows, widths=None, size=9, align_right_from=1):
    t = d.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(str(h)); r.bold = True; r.font.size = Pt(size)
        shade(c, "E7ECF3")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]; r = p.add_run(str(v)); r.font.size = Pt(size)
            if i >= align_right_from: p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    d.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def para(d, text, bold=False, italic=False, size=None):
    p = d.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    return p


def rich(d, parts, style=None):
    p = d.add_paragraph(style=style)
    for txt, b in parts:
        r = p.add_run(txt); r.bold = b
    return p


def numbered(d, items):
    for n, it in enumerate(items, 1):
        p = d.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.3); p.paragraph_format.first_line_indent = Inches(-0.25)
        p.paragraph_format.space_after = Pt(2)
        p.add_run(f"{n}.  ")
        if isinstance(it, tuple):
            r = p.add_run(it[0]); r.bold = True; p.add_run(it[1])
        else:
            p.add_run(it)


def pic(d, name, w=6.4):
    d.add_picture(str(CH / name), width=Inches(w)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


# ---------- numbers used in the text ----------
hold = R["holdout_table"]
ht = R["holdout_total"]
plan = R["plan_table"]
chosen = R["chosen_model"]
beat = [r for r in hold if r["beats_baseline"]]
nb, ns = len(beat), len(hold)
snaive_tied = [nice(r["segment"]) for r in hold if r["model"] == "Seasonal naive"]
worst = nice(R["least_reliable_segment"])
fc_first, fc_last = R["forecast_first_week"], R["forecast_last_week"]
peak_row = max(plan, key=lambda r: r["expected_visits"])
s1 = "met" if R["success_70pct_segments"] else "NOT met"
s2 = "met" if R["success_mape_below_15"] else "NOT met"
models_txt = ", ".join(R["models_run"])
missing = R["models_not_available"]

# =====================================================================
# 1. PROJECT REPORT (Word)
# =====================================================================
d = base_doc()
t = d.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("Hospital Demand Forecasting"); r.bold = True; r.font.size = Pt(22); r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
t = d.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
t.add_run("13-week OPD forecast with time-series models and planning scenarios").italic = True
t = d.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
t.add_run("Nikita Pradip Shinde  |  Yuva Intern project report  |  December 2026")

d.add_heading("Important note on the data", 1)
para(d, "The anonymised hospital dataset described in the project brief was not available to me. To complete the project, I generated a "
        "SYNTHETIC dataset of about 500,000 rows that imitates the brief (4 clinics, free-text diagnosis, age typed as date of birth, "
        "missing discharge dates, a system outage, a duplicate upload, Diwali/Holi effects and a dengue-season surge). All numbers in this report "
        "come from that simulated data and from the code in the GitHub repository; they are not real hospital figures. The pipeline is written so that "
        "the real file can be dropped in and the whole analysis re-run.")

d.add_heading("1. Objective", 1)
para(d, "Planners at a network of community clinics in Pune set targets using last year's numbers plus a guess and were caught out during "
        "dengue-season OPD surges. The objective is to forecast the next 13 weeks of OPD visits for each key segment (diagnosis group), "
        "quantify the uncertainty, and convert the forecast into a practical plan for beds, staff and follow-up calls.")

d.add_heading("2. Data and cleaning", 1)
para(d, f"The raw file has {fmt(R['rows_raw'])} records from {R['hospitals']} clinics covering {R['weeks']} weeks "
        f"({R['first_week']} to the week of {R['last_week']}). Record types are OPD visits, lab tests, billing and admissions. "
        "Cleaning steps:")
numbered(d, [
    ("Duplicates: ", f"{fmt(R['duplicates_removed'])} exact duplicate rows (one clinic-day uploaded several times) were removed."),
    ("Free-text diagnosis: ", f"{fmt(R['diagnosis_unique_texts'])} different spellings were mapped to six segments (Respiratory, Fever/Dengue, Gastro, "
     f"Chronic care, Injury/Ortho, Other) using keyword rules ({R['map_share'].get('rule', 0) * 100:.0f}% of rows) and fuzzy matching against a reference "
     f"vocabulary for typos ({R['map_share'].get('fuzzy', 0) * 100:.0f}% of rows)."),
    ("Age: ", f"{fmt(R['age_dob_rows'])} rows had a date of birth typed in the age field; age was calculated from it. {fmt(R['age_invalid_rows'])} impossible values "
     "were replaced by the segment median."),
    ("Discharge dates: ", f"{fmt(R['discharge_missing'])} of {fmt(R['admissions'])} admissions had no discharge date; length of stay was filled with the segment median."),
    ("Weekly aggregation: ", f"OPD visits were counted per week (Monday to Sunday) and segment, giving {fmt(R['opd_rows'])} OPD visits in total."),
    ("Gaps: ", f"{R['outage_hospital_weeks']} clinic-weeks ({'; '.join(R['outage_detail'])}) were detected as a system outage (almost no records) and imputed from the other "
     "clinics using that clinic's normal share of each segment."),
    ("Outliers: ", "weekly values more than four robust standard deviations from a centred rolling median were clipped (relative distance is used so that "
     f"genuine seasonal surges are not removed). Clipped weeks per segment: " + ", ".join(f"{nice(k)} {v}" for k, v in R['outliers_clipped'].items()) + "."),
    ("Holiday effects: ", "Diwali and Holi weeks were flagged because their dates change every year. In the total series, holiday weeks run about "
     f"{abs(R['holiday_week_effect_pct']):.0f}% below normal after allowing for trend and seasonality."),
])
pic(d, "01_trend_seasonality_holidays.png")
para(d, f"Total demand averages about {fmt(R['total_weekly_mean'])} visits a week and grows by roughly {R['total_growth_pct_per_year']:.0f}% a year, "
        "with a strong seasonal pattern (the dengue-season surge is the most visible).", italic=True)

d.add_heading("3. Models", 1)
numbered(d, [
    ("Seasonal naive (baseline): ", "forecast = the same week last year."),
    ("ETS (Holt-Winters): ", "damped additive trend with multiplicative 52-week seasonality, parameters fitted by least squares."),
    ("Gradient boosting with lag features: ", "uses visits 13, 26 and 52 weeks earlier (so a 13-week forecast needs no recursive guessing), "
     "seasonal sine/cosine terms and Diwali/Holi flags; targets are scaled by the recent 52-week level so growth is not lost."),
])
if missing:
    para(d, f"Models evaluated in this run: {models_txt}. {' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} supported by the code but were not installed in the "
            "environment used to produce these results; after `pip install statsmodels prophet` the same script evaluates them automatically and all "
            "tables, charts and documents can be regenerated.")

d.add_heading("4. Backtesting and model selection", 1)
para(d, "Rolling-origin backtesting was used: six origins, each forecasting the following 13 weeks. The first five folds choose the best model "
        "for each segment (lowest mean MAPE). The last fold, the final 13 weeks of data, is a hold-out that is never used for selection. "
        "Choosing a model per segment avoids forcing one model on segments with very different behaviour.")
mods = R["models_run"]
rows = []
for s in [x for x in R["selection_mape"] if x != "TOTAL"] + ["TOTAL"]:
    rows.append([nice(s)] + [f"{R['selection_mape'][s][m]:.1f}" for m in mods] + [chosen[s]])
table(d, ["Segment"] + [m + " MAPE %" for m in mods] + ["Chosen"], rows, size=8.5, align_right_from=1)
pic(d, "05_model_comparison_mape.png", 6.0)

d.add_heading("5. Hold-out results", 1)
rows = [[nice(r["segment"]), r["model"], f"{r['mape_model']:.1f}", f"{r['mape_snaive']:.1f}", f"{r['bias_pct']:+.1f}",
         "Yes" if r["beats_baseline"] else ("Tie (same model)" if r["model"] == "Seasonal naive" else "No"), f"{r['coverage80_pct']:.0f}"] for r in hold]
table(d, ["Segment", "Chosen model", "MAPE %", "Baseline MAPE %", "Bias %", "Beats baseline", "80% interval coverage %"], rows, size=8.5, align_right_from=2)
pic(d, "03_holdout_backtest_by_segment.png")
d.add_heading("Success criteria", 2)
numbered(d, [
    ("Chosen models beat the seasonal-naive baseline on at least 70% of segments: ",
     f"{nb} of {ns} segments ({R['pct_segments_beat_baseline']:.0f}%) - {s1}."
     + (f" In {', '.join(snaive_tied)} the chosen model is the baseline itself, so it cannot beat it." if snaive_tied else "")),
    ("Overall MAPE below 15% on the hold-out: ",
     f"MAPE on total weekly visits is {ht['mape_reconciled']:.1f}% (reconciled) and {ht['mape_bottom_up']:.1f}% (bottom-up) - {s2}. "
     f"The average segment-level MAPE is {R['mean_segment_mape_holdout']:.1f}% against {R['mean_segment_mape_snaive_holdout']:.1f}% for the baseline."),
])
para(d, "Segment-level errors are larger than the total because random noise is bigger in small series and partly cancels when segments are added up.")
pic(d, "04_rolling_origin_total.png")

d.add_heading("6. Forecast for the next 13 weeks", 1)
para(d, f"The forecast covers weeks starting {fc_first} to {fc_last}. Expected total OPD visits are about {fmt(R['forecast_total_13w'])} "
        f"(80% interval {fmt(R['forecast_total_13w_lo80'])} to {fmt(R['forecast_total_13w_hi80'])}), compared with {fmt(R['last_13w_actual_total'])} in the last 13 weeks of data. "
        "Prediction intervals come from the empirical ratio of actual to forecast in the six backtest folds (80% and 95% levels).")
pic(d, "06_forecast_by_segment.png")
pic(d, "07_forecast_total.png", 5.6)

d.add_heading("7. Planning table: beds, staff, follow-up calls", 1)
a = R["assumptions"]
para(d, "Visits are converted into resource needs with the admission rate and average length of stay of each segment taken from the data, and the "
        f"following assumptions (to be replaced by the network's real policy): target bed occupancy {a['occupancy_target'] * 100:.0f}%, "
        f"{a['patients_per_doctor_per_day']} OPD patients per doctor per day over {a['clinic_days_per_week']} clinic days, {a['nurses_per_doctor']} nurses per doctor, "
        f"{a['followup_call_share'] * 100:.0f}% of visits needing a follow-up call, and {a['calls_per_caller_per_day']} calls per caller per day. "
        "P80 columns plan for a busy week (80th percentile of the forecast).")
rows = [[r["week_start"], fmt(r["expected_visits"]), fmt(r["visits_P80"]), r["beds_needed"], r["beds_P80"], r["doctors_fte"], r["doctors_P80"],
         r["nurses_P80"], fmt(r["followup_calls"]), r["callers_P80"]] for r in plan]
table(d, ["Week starting", "Visits", "Visits P80", "Beds", "Beds P80", "Doctors", "Doctors P80", "Nurses P80", "Follow-up calls", "Callers P80"],
      rows, size=8, align_right_from=1)

d.add_heading("8. Stretch requirements", 1)
d.add_heading("Reconciled forecast", 2)
para(d, f"Bottom-up segment forecasts do not automatically add up to the forecast of the total series. They were scaled proportionally so that the segments "
        f"sum to the total (maximum rounding gap {R['reconcile_max_gap']} visits). On the hold-out, MAPE on total visits was {ht['mape_bottom_up']:.1f}% bottom-up, "
        f"{ht['mape_total_model']:.1f}% for the total-series model ({ht['total_model']}) and {ht['mape_reconciled']:.1f}% reconciled; the reconciled version is used for the planning table "
        "because it is coherent across segments.")
d.add_heading("Promotion / price-change scenario", 2)
sa = R["scenario_assumptions"]; sc = R["scenario"]
para(d, f"Scenario (assumption-based, not estimated from data): a {sa['price_cut_pct']}% cut in the OPD fee with price elasticity {sa['price_elasticity']} (about +3% visits in all segments) "
        f"and a free health-check camp lifting Chronic care by {sa['extra_uplift_pct']['Chronic_Care']}% and Other by {sa['extra_uplift_pct']['Other']}%, during weeks {sa['weeks_in_horizon']} of the horizon. "
        f"Result: about {fmt(sc['extra_visits_total'])} extra visits ({sc['extra_visits_pct_of_13w']}% of the 13-week total); the busiest extra week is {sc['peak_extra_week']} "
        f"with about {sc['peak_extra_visits']} extra visits, which needs {sc['doctors_increase_peak']} more doctor FTE at peak and {sc['beds_increase_peak']} more beds. See scenario_promotion.csv.")
pic(d, "08_scenario_promotion.png", 5.6)

d.add_heading("9. Where the forecast is least reliable, and why", 1)
hz = R["mape_by_horizon"]
numbered(d, [
    ("Holiday weeks. ", f"Average error in Diwali/Holi weeks was {R['holiday_week_mape']:.0f}% against {R['normal_week_mape']:.0f}% in normal weeks ({R['holiday_week_n']} holiday weeks observed in the backtests). "
     "Festival dates move every year and only a few examples exist, so models learn them poorly."
     + (" The current 13-week horizon contains no Diwali or Holi week." if not R["holi_week_in_horizon"] else "")),
    (f"{worst} segment. ", f"It has the highest error across all folds ({R['seg_mape_all_folds'][R['least_reliable_segment']]:.1f}% MAPE) because the size of the dengue surge changes a lot from year to year "
     "while we have only four seasons of history; a simple 'same week last year' rule was best for this segment, which is itself a sign the models cannot yet explain the surge."),
    ("Small segments. ", "Injury/Ortho and Other have the widest relative intervals (" + ", ".join(f"{nice(k)} {v:.0f}%" for k, v in R["interval_width80_pct"].items() if k in ("Injury_Ortho", "Other")) +
     " wide at 80%) because weekly counts are small and noisy."),
    ("Longer horizons and interval coverage. ", f"Average error is {hz[0]:.1f}% one week ahead and {hz[-1]:.1f}% thirteen weeks ahead (it does not fall steadily because seasonal weeks differ in difficulty). "
     f"On the hold-out the 80% intervals contained {R['coverage80_mean_pct']:.0f}% of actual values on average, so intervals may be slightly too narrow or too wide in some segments; "
     "they are based on a small number of backtest errors."),
    ("Missing drivers. ", "No weather, rainfall, outbreak alerts or local events were used. A sudden outbreak or policy change would not be anticipated."),
])
pic(d, "09_reliability.png", 6.0)

d.add_heading("10. Limitations and next steps", 1)
numbered(d, [
    "The data is synthetic; conclusions about real clinics need the real dataset. Because the data was generated with known patterns, the models can look better than they would on real records.",
    (f"{' and '.join(missing)} not run in this version; install statsmodels and prophet and re-run to compare them." if missing else "All planned models were run."),
    "Add rainfall/temperature and a dengue case-count feed as external regressors for the Fever/Dengue segment.",
    "Replace the planning assumptions (occupancy, doctor workload, follow-up share) with the network's real policy values.",
    "Re-fit and re-check the forecast every month, tracking the hold-out MAPE and interval coverage as the new weeks arrive.",
])

d.add_heading("11. Deliverables and how to run", 1)
numbered(d, [
    "hospital_demand_forecasting.ipynb - forecasting notebook (also available as forecast_pipeline.py)",
    "outputs/forecast_reconciled.csv, forecast_bottom_up.csv, forecast_total.csv - forecasts with 80% and 95% intervals",
    "outputs/charts/ - backtest, forecast, reliability and scenario charts",
    "outputs/planning_table.csv, scenario_promotion.csv and the 2-page planning memo",
    "To re-run: pip install -r requirements.txt; python generate_data.py; python forecast_pipeline.py; python build_docs.py",
])
d.save(OUT / "Hospital_Demand_Forecasting_Project_Report.docx")

# =====================================================================
# 2. TWO-PAGE PLANNING MEMO
# =====================================================================
m = base_doc(margin=0.8, size=10)
p = m.add_paragraph(); r = p.add_run("MEMO"); r.bold = True; r.font.size = Pt(18); r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
for k, v in [("To:", "Clinic Network Planning Team, Pune"), ("From:", "Nikita Shinde, Forecasting Intern"),
             ("Date:", "5 December 2026"), ("Subject:", f"OPD demand plan for the next 13 weeks ({fc_first} to {fc_last})")]:
    rich(m, [(k + " ", True), (v, False)]).paragraph_format.space_after = Pt(0)
para(m, "Note: this memo is based on a synthetic dataset created because the real anonymised data was not available; treat figures as a demonstration of the method.", italic=True, size=9)

m.add_heading("Headline", 1)
para(m, f"We expect about {fmt(R['forecast_total_13w'])} OPD visits over the next 13 weeks (80% range {fmt(R['forecast_total_13w_lo80'])} to {fmt(R['forecast_total_13w_hi80'])}), "
        f"roughly {fmt(R['forecast_total_13w'] / 13)} a week. Plan staffing and beds for the busy-week (P80) column below rather than the average, "
        f"because the 80% upper bound is about {(R['forecast_total_13w_hi80'] / R['forecast_total_13w'] - 1) * 100:.0f}% above the expected value. "
        f"On the last 13 weeks of data, which the model had never seen, the forecast of total weekly visits was off by {ht['mape_reconciled']:.1f}% on average, "
        f"against {ht['mape_snaive_total']:.1f}% for a simple same-week-last-year forecast.")

m.add_heading("Weekly planning table", 1)
rows = [[r["week_start"], fmt(r["expected_visits"]), fmt(r["visits_P80"]), r["beds_needed"], r["beds_P80"], r["doctors_P80"], r["nurses_P80"],
         fmt(r["followup_calls_P80"]), r["callers_P80"]] for r in plan]
table(m, ["Week starting", "Expected visits", "Busy-week visits (P80)", "Beds", "Beds (P80)", "Doctors (P80)", "Nurses (P80)", "Follow-up calls (P80)", "Callers (P80)"],
      rows, size=8, align_right_from=1)
para(m, f"Assumptions: {a['occupancy_target'] * 100:.0f}% target bed occupancy; {a['patients_per_doctor_per_day']} patients per doctor per day, {a['clinic_days_per_week']} days a week; "
        f"{a['nurses_per_doctor']} nurses per doctor; {a['followup_call_share'] * 100:.0f}% of visits get a follow-up call, {a['calls_per_caller_per_day']} calls per caller per day. "
        "Admission rate and length of stay come from the data. Network-wide totals, FTE rounded up.", size=8.5, italic=True)

m.add_heading("Recommendations", 1)
numbered(m, [
    ("Set targets from the P80 column. ", f"Peak expected demand is the week of {peak_row['week_start']} (about {fmt(peak_row['expected_visits'])} visits, "
     f"up to {fmt(peak_row['visits_P80'])} in a busy week), needing about {R['plan_peak_beds_p80']} beds and {R['plan_peak_doctors_p80']} doctor FTE at P80."),
    ("Keep a flexible reserve for Fever/Dengue. ", "It is the least predictable segment; keep a small float of doctors and beds that can be redeployed if weekly visits run above plan."),
    ("Review the plan every month. ", "Compare actual visits with the forecast and its 80% range; if two weeks in a row fall outside the range, re-run the model."),
    ("Promotion decisions. ", f"A 10% fee cut plus a health-check camp in weeks {sa['weeks_in_horizon']} adds only about {fmt(sc['extra_visits_total'])} visits ({sc['extra_visits_pct_of_13w']}%); "
     f"peak extra is about {sc['peak_extra_visits']} visits in the week of {sc['peak_extra_week']}, which the P80 staffing largely absorbs "
     f"(+{sc['doctors_increase_peak']} doctor FTE, +{sc['beds_increase_peak']} beds at peak). This scenario uses assumed effects, not measured ones."),
])

m.add_heading("Where to be careful", 1)
numbered(m, [
    (f"{worst}: ", f"highest forecast error ({R['seg_mape_all_folds'][R['least_reliable_segment']]:.0f}% on average) because surge size differs each year and we have only four seasons of history."),
    ("Festival weeks: ", f"errors were about {R['holiday_week_mape']:.0f}% in Diwali/Holi weeks versus {R['normal_week_mape']:.0f}% otherwise" +
     ("; no such week falls in this 13-week window." if not R["holi_week_in_horizon"] else ".")),
    ("Not modelled: ", "weather, outbreak alerts and local events. If a dengue outbreak is declared, increase the Fever/Dengue plan manually."),
])
m.save(OUT / "Planning_Memo_2_pages.docx")

# =====================================================================
# 3. SUBMISSION DESCRIPTION (>= 200 words)
# =====================================================================
desc = (
f"In this project, I built a 13-week demand forecast for OPD visits across a network of four community clinics in Pune, and converted it into a practical plan for beds, staff and follow-up calls. "
f"Because the real anonymised dataset was not available to me, I generated a synthetic dataset of about {R['rows_raw'] / 1000:.0f},000 rows that follows the problem statement: free-text diagnosis, age typed as date of birth in some rows, "
f"missing discharge dates, a system outage, duplicate uploads and dengue-season and festival effects. All results therefore describe the method, not real hospital numbers.\n\n"
f"First, I cleaned the data. I removed {fmt(R['duplicates_removed'])} duplicate rows, mapped diagnosis text to six segments using keyword rules and fuzzy matching, converted dates of birth into age and filled missing discharge dates with segment medians. "
f"I then aggregated visits to weekly series per segment, imputed the outage weeks, clipped outliers using a robust rule and flagged Diwali and Holi weeks.\n\n"
f"Next, I built a seasonal naive baseline, an ETS (Holt-Winters) model and a gradient boosting model with lag features, and compared them using rolling-origin backtesting with MAPE and bias, choosing the best model for each segment. "
f"On a hold-out of the final 13 weeks, the chosen models beat the baseline in {nb} of {ns} segments and the MAPE on total weekly visits was {ht['mape_reconciled']:.1f}%. "
f"I produced forecasts with 80% and 95% prediction intervals, reconciled them so that the segments add up to the total, and built a planning table plus a promotion and price-change scenario. "
f"The report also explains where the forecast is least reliable: the {worst} segment, festival weeks and small segments.\n\n"
f"Tools used: Python, pandas, NumPy, SciPy, scikit-learn, matplotlib and python-docx. The notebook, forecast CSV, charts, report and planning memo are available in the GitHub repository."
)
(OUT / "project_description.txt").write_text(desc, encoding="utf-8")
print("Description words:", len(desc.split()))
print("Built: report, memo, description")

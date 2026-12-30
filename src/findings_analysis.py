
import pandas as pd
from pathlib import Path

raw_folder = Path("data/raw")

months = pd.period_range(
    "2025-11", "2026-10", freq="M"
)

required_columns = [
    "TICKET_ID", "CREATED", "CLOSED",
    "ISSUE", "AREA", "STATE", "VIA",
    "CUST_ID", "PLAN"
]

all_data = []
monthly_summary = []

print("READING MONTHLY FILES")
print("-" * 50)

for month in months:

    filename = f"TB_tickets_{month.year}_{month.month:02d}.csv"
    file_path = raw_folder / filename

    if not file_path.exists():
        raise FileNotFoundError(filename)

    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
        usecols=required_columns
    )

    df["source_file"] = filename
    df["source_row"] = range(2, len(df) + 2)

    all_data.append(df)

    monthly_summary.append({
        "Month": str(month),
        "Rows": len(df)
    })

    print(filename, ":", len(df), "rows")

combined_df = pd.concat(
    all_data,
    ignore_index=True
)

summary = pd.DataFrame(monthly_summary)

print("\nMONTHLY DATA SUMMARY")
print(summary.to_string(index=False))

print("\nTOTAL FILES:", len(all_data))
print("TOTAL ROWS:", len(combined_df))
print("TOTAL COLUMNS:", len(combined_df.columns))

print("\nMISSING VALUE COUNTS:")
print(combined_df.eq("").sum())

print("\nUNIQUE TICKET IDS:")
print(combined_df["TICKET_ID"].nunique())

print("\nDUPLICATE TICKET ID ROWS:")
print(combined_df["TICKET_ID"].duplicated().sum())

print("\nDATA VERIFICATION:")

if len(all_data) == 12 and len(combined_df) == 34760:
    print("PASS: All twelve monthly files accounted for.")
else:
    print("FAIL: Check source files and row counts.")


print("\n" + "=" * 50)
print("DATA QUALITY CHECK")
print("=" * 50)

df = combined_df.copy()

text_columns = [
    "TICKET_ID", "ISSUE", "AREA",
    "STATE", "VIA", "CUST_ID", "PLAN"
]

for col in text_columns:
    df[col] = df[col].str.strip()

for col in ["ISSUE", "AREA", "STATE", "PLAN"]:
    df[col] = df[col].str.upper()

df["AREA"] = df["AREA"].replace(
    "", "UNALLOCATED"
)

def parse_dates(series):
    result = pd.Series(
        pd.NaT,
        index=series.index,
        dtype="datetime64[ns]"
    )

    formats = [
        "%d-%m-%Y %H:%M",
        "%d/%m/%y %I:%M %p",
        "%Y-%m-%dT%H:%M:%S"
    ]

    for fmt in formats:
        parsed = pd.to_datetime(
            series.str.strip(),
            format=fmt,
            errors="coerce"
        )

        result = result.fillna(parsed)

    return result

df["created_at"] = parse_dates(df["CREATED"])
df["closed_at"] = parse_dates(df["CLOSED"])

quality_checks = {
    "Missing ticket ID":
        df["TICKET_ID"].eq("").sum(),

    "Invalid creation date":
        df["created_at"].isna().sum(),

    "Invalid closing date":
        (
            df["CLOSED"].str.strip().ne("")
            & df["closed_at"].isna()
        ).sum(),

    "Closing before creation":
        (
            df["closed_at"] < df["created_at"]
        ).sum(),

    "Duplicate ticket ID rows":
        df["TICKET_ID"].duplicated().sum(),

    "Missing customer ID":
        df["CUST_ID"].eq("").sum(),

    "Unallocated area":
        df["AREA"].eq("UNALLOCATED").sum(),

    "TEST records":
        df["ISSUE"].eq("TEST").sum(),

    "Installation and billing":
        df["ISSUE"].isin(
            ["INSTALLATION", "BILLING"]
        ).sum()
}

quality_summary = pd.DataFrame(
    quality_checks.items(),
    columns=["Quality Issue", "Count"]
)

print("\nQUALITY SUMMARY:")
print(quality_summary.to_string(index=False))

print("\nISSUE CATEGORIES:")
print(df["ISSUE"].value_counts().to_string())

print("\nAREA NAMES:")
print(df["AREA"].value_counts().to_string())

print("\nTICKET STATUS:")
print(df["STATE"].value_counts().to_string())

print("\nPLAN TYPES:")
print(df["PLAN"].value_counts().to_string())

print("\nOriginal source rows:", len(combined_df))
print("Current working rows:", len(df))

print("\nDATA QUALITY INSPECTION COMPLETED")

print("\n" + "=" * 50)
print("REPEAT COMPLAINT ANALYSIS")
print("=" * 50)

if len(combined_df) != 34760:
    raise ValueError("Source row count does not match")

analysis_df = df.copy()

issue_mapping = {
    "NO INTERNET": "NO INTERNET",
    "LINK DOWN": "LINK DOWN",
    "ONT FAULT": "ONT FAULT",
    "FREQUENT DISCONNECTION": "FREQUENT DISCONNECTION",
    "SLOW SPEED": "SLOW SPEED",
    "WIFI ISSUE": "WIFI ISSUE"
}

analysis_df["issue_group"] = (
    analysis_df["ISSUE"].map(issue_mapping)
)

print("\nUNMAPPED ISSUE CATEGORIES:")
print(
    analysis_df.loc[
        analysis_df["issue_group"].isna(),
        "ISSUE"
    ].value_counts().to_string()
)

analysis_df = analysis_df[
    analysis_df["TICKET_ID"].ne("")
    & analysis_df["created_at"].notna()
    & (
        analysis_df["CLOSED"].str.strip().eq("")
        | analysis_df["closed_at"].notna()
    )
    & ~(
        analysis_df["closed_at"]
        < analysis_df["created_at"]
    )
    & analysis_df["issue_group"].notna()
].copy()

duplicate_mask = analysis_df[
    "TICKET_ID"
].duplicated(keep=False)

duplicate_rows = duplicate_mask.sum()

analysis_df = analysis_df[
    ~duplicate_mask
].copy()

missing_customer = analysis_df[
    "CUST_ID"
].eq("").sum()

analysis_df = analysis_df[
    analysis_df["CUST_ID"].ne("")
].copy()

analysis_df = analysis_df.sort_values(
    ["CUST_ID", "issue_group", "created_at",
     "TICKET_ID"]
)

analysis_df["previous_complaint"] = (
    analysis_df.groupby(
        ["CUST_ID", "issue_group"]
    )["created_at"].shift(1)
)

analysis_df["days_since_previous"] = (
    analysis_df["created_at"].dt.normalize()
    - analysis_df["previous_complaint"].dt.normalize()
).dt.days

analysis_df["is_repeat"] = (
    analysis_df["days_since_previous"]
    .between(0, 7)
)

analysis_df["month"] = (
    analysis_df["created_at"]
    .dt.to_period("M")
    .astype(str)
)

total_tickets = len(analysis_df)

repeat_tickets = int(
    analysis_df["is_repeat"].sum()
)

non_repeat_tickets = (
    total_tickets - repeat_tickets
)

repeat_rate = (
    repeat_tickets / total_tickets * 100
    if total_tickets else 0
)

print("\nPRELIMINARY ANALYSIS RESULTS")
print("-" * 50)

print("Source records:", len(df))
print("Duplicate ID rows excluded:", duplicate_rows)
print("Missing customer IDs excluded:", missing_customer)
print("Eligible tickets:", total_tickets)
print("Total excluded:", len(df) - total_tickets)
print("Repeat complaints:", repeat_tickets)
print("Non-repeat complaints:", non_repeat_tickets)
print("Repeat rate:", round(repeat_rate, 1), "%")

monthly_repeat = analysis_df.groupby(
    "month"
).agg(
    total_tickets=("TICKET_ID", "count"),
    repeat_tickets=("is_repeat", "sum")
).reset_index()

monthly_repeat["repeat_rate"] = (
    monthly_repeat["repeat_tickets"]
    / monthly_repeat["total_tickets"] * 100
).round(1)

print("\nMONTHLY REPEAT COMPLAINT SUMMARY:")
print(monthly_repeat.to_string(index=False))

print("\nREPEAT COMPLAINT ANALYSIS COMPLETED")

print("\n" + "=" * 50)
print("AREA-WISE REPEAT COMPLAINT ANALYSIS")
print("=" * 50)

if analysis_df.empty:
    raise ValueError("No eligible tickets available")

area_summary = analysis_df.groupby("AREA").agg(
    total_tickets=("TICKET_ID", "count"),
    repeat_tickets=("is_repeat", "sum"),
    unique_customers=("CUST_ID", "nunique")
).reset_index()

area_summary["non_repeat_tickets"] = (
    area_summary["total_tickets"]
    - area_summary["repeat_tickets"]
)

area_summary["repeat_rate"] = (
    area_summary["repeat_tickets"]
    / area_summary["total_tickets"] * 100
)

area_summary = area_summary.sort_values(
    "repeat_tickets",
    ascending=False
)

print("\nAREA-WISE SUMMARY:")

print(
    area_summary.round(1).to_string(index=False)
)

print("\nTOP 5 AREAS BY REPEAT COMPLAINT COUNT:")

print(
    area_summary.head(5)
    .round(1).to_string(index=False)
)

ranked_areas = area_summary[
    area_summary["AREA"] != "UNALLOCATED"
].sort_values(
    "repeat_rate",
    ascending=False
)

print("\nTOP 5 AREAS BY REPEAT COMPLAINT RATE:")

print(
    ranked_areas.head(5)
    .round(1).to_string(index=False)
)

print("\nAREA-WISE RECONCILIATION:")

print(
    "Total tickets match:",
    area_summary["total_tickets"].sum()
    == total_tickets
)

print(
    "Repeat tickets match:",
    area_summary["repeat_tickets"].sum()
    == repeat_tickets
)

print("\nAREA-WISE ANALYSIS COMPLETED")

print("\n" + "=" * 50)
print("ISSUE-WISE REPEAT COMPLAINT ANALYSIS")
print("=" * 50)

issue_summary = analysis_df.groupby(
    "issue_group"
).agg(
    total_tickets=("TICKET_ID", "count"),
    repeat_tickets=("is_repeat", "sum"),
    unique_customers=("CUST_ID", "nunique")
).reset_index()

issue_summary["non_repeat_tickets"] = (
    issue_summary["total_tickets"]
    - issue_summary["repeat_tickets"]
)

issue_summary["repeat_rate"] = (
    issue_summary["repeat_tickets"]
    / issue_summary["total_tickets"] * 100
)

issue_summary["repeat_contribution"] = (
    issue_summary["repeat_tickets"]
    / repeat_tickets * 100
    if repeat_tickets else 0
)

issue_summary = issue_summary.sort_values(
    "repeat_tickets",
    ascending=False
)

print("\nISSUE-WISE SUMMARY:")
print(
    issue_summary.round(1).to_string(index=False)
)

print("\nTOP 3 ISSUES BY REPEAT COUNT:")
print(
    issue_summary.head(3)
    .round(1).to_string(index=False)
)

print("\nTOP 3 ISSUES BY REPEAT RATE:")
print(
    issue_summary.sort_values(
        "repeat_rate",
        ascending=False
    ).head(3).round(1).to_string(index=False)
)

print("\nISSUE-WISE RECONCILIATION:")

print(
    "Total tickets match:",
    issue_summary["total_tickets"].sum()
    == total_tickets
)

print(
    "Repeat tickets match:",
    issue_summary["repeat_tickets"].sum()
    == repeat_tickets
)

print("\nISSUE-WISE ANALYSIS COMPLETED")

print("\n" + "=" * 50)
print("WORST FIVE AREAS ANALYSIS")
print("=" * 50)

allocated_areas = area_summary[
    area_summary["AREA"] != "UNALLOCATED"
].copy()

if len(allocated_areas) < 5:
    raise ValueError("Fewer than five areas available")

average_repeat_rate = (
    allocated_areas["repeat_tickets"].sum()
    / allocated_areas["total_tickets"].sum()
    * 100
)

worst_five = allocated_areas.sort_values(
    ["repeat_rate", "repeat_tickets", "AREA"],
    ascending=[False, False, True]
).head(5).copy()

worst_five["rank"] = range(1, 6)

worst_five["average_repeat_rate"] = (
    average_repeat_rate
)

worst_five["performance_gap"] = (
    worst_five["repeat_rate"]
    - average_repeat_rate
)

worst_five["expected_repeat_tickets"] = (
    worst_five["total_tickets"]
    * average_repeat_rate / 100
)

worst_five["excess_repeat_tickets"] = (
    worst_five["repeat_tickets"]
    - worst_five["expected_repeat_tickets"]
).clip(lower=0)

print("\nOVERALL AREA REPEAT RATE:")
print(round(average_repeat_rate, 1), "%")

print("\nWORST FIVE AREAS:")

columns = [
    "rank",
    "AREA",
    "total_tickets",
    "repeat_tickets",
    "repeat_rate",
    "average_repeat_rate",
    "performance_gap",
    "expected_repeat_tickets",
    "excess_repeat_tickets"
]

print(
    worst_five[columns]
    .round(1)
    .to_string(index=False)
)

total_excess_repeats = (
    worst_five["excess_repeat_tickets"].sum()
)

print("\nWORST FIVE AREAS SUMMARY:")

print(
    "Total tickets:",
    worst_five["total_tickets"].sum()
)

print(
    "Total repeat complaints:",
    worst_five["repeat_tickets"].sum()
)

print(
    "Potentially avoidable repeat complaints:",
    round(total_excess_repeats, 1)
)

print("\nWORST FIVE AREAS ANALYSIS COMPLETED")

print("\n" + "=" * 50)
print("TECHNICIAN VISIT SAVINGS ESTIMATION")
print("=" * 50)

number_of_months = 12

worst_five["monthly_avoidable_repeats"] = (
    worst_five["excess_repeat_tickets"]
    / number_of_months
)

worst_five["visits_saved_25"] = (
    worst_five["monthly_avoidable_repeats"] * 0.25
)

worst_five["visits_saved_50"] = (
    worst_five["monthly_avoidable_repeats"] * 0.50
)

worst_five["visits_saved_100"] = (
    worst_five["monthly_avoidable_repeats"]
)

monthly_avoidable_repeats = (
    total_excess_repeats / number_of_months
)

scenario_summary = pd.DataFrame({
    "Scenario": [
        "Conservative",
        "Moderate",
        "Upper estimate"
    ],
    "Visit share (%)": [25, 50, 100],
    "Annual visits saved": [
        total_excess_repeats * 0.25,
        total_excess_repeats * 0.50,
        total_excess_repeats
    ],
    "Monthly visits saved": [
        monthly_avoidable_repeats * 0.25,
        monthly_avoidable_repeats * 0.50,
        monthly_avoidable_repeats
    ]
})

print("\nAREA-WISE MONTHLY SAVINGS:")

print(
    worst_five[[
        "AREA",
        "excess_repeat_tickets",
        "monthly_avoidable_repeats",
        "visits_saved_25",
        "visits_saved_50",
        "visits_saved_100"
    ]].round(1).to_string(index=False)
)

print("\nTECHNICIAN VISIT SAVING SCENARIOS:")

print(
    scenario_summary.round(1)
    .to_string(index=False)
)

print("\nFINAL PRELIMINARY ESTIMATION:")

print(
    "Annual avoidable repeat complaints:",
    round(total_excess_repeats, 1)
)

print(
    "Monthly avoidable repeat complaints:",
    round(monthly_avoidable_repeats, 1)
)

print(
    "Moderate scenario - monthly visits saved:",
    round(monthly_avoidable_repeats * 0.50, 1)
)

print("\nASSUMPTIONS:")
print("1. Worst five areas match the overall average.")
print("2. Ticket volume remains unchanged.")
print("3. One visit per visit-requiring repeat.")
print("4. Actual technician visit data is unavailable.")
print("5. Visit percentages are scenario assumptions.")
print("6. Results require final data validation.")

print("\nTECHNICIAN VISIT ESTIMATION COMPLETED")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

print("\n" + "=" * 50)
print("GENERATING FINDINGS REPORT CHARTS")
print("=" * 50)

charts_folder = Path("reports/charts")
charts_folder.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 15,
    "axes.labelsize": 11,
    "figure.facecolor": "white"
})

def save_chart(filename):
    plt.figtext(
        0.5, 0.01,
        "CivicPulse | Preliminary analysis | Nov 2025 - Oct 2026",
        ha="center",
        fontsize=9
    )

    plt.tight_layout(rect=[0, 0.04, 1, 1])

    plt.savefig(
        charts_folder / filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()
    print("Created:", filename)


# CHART 1: Monthly repeat complaints

plt.figure(figsize=(11, 6))

plt.plot(
    monthly_repeat["month"],
    monthly_repeat["repeat_tickets"],
    marker="o",
    linewidth=2
)

plt.title("Monthly Repeat Complaint Trend")
plt.xlabel("Month")
plt.ylabel("Repeat Complaints")
plt.xticks(rotation=45)
plt.grid(alpha=0.25)

save_chart("01_monthly_repeat_trend.png")


# CHART 2: Area-wise repeat complaints

top_areas = area_summary[
    area_summary["AREA"] != "UNALLOCATED"
].nlargest(
    10, "repeat_tickets"
).sort_values("repeat_tickets")

plt.figure(figsize=(11, 6))

bars = plt.barh(
    top_areas["AREA"],
    top_areas["repeat_tickets"]
)

plt.bar_label(bars, padding=3)
plt.margins(x=0.15)

plt.title("Top 10 Areas by Repeat Complaints")
plt.xlabel("Repeat Complaints")
plt.ylabel("Service Area")

save_chart("02_area_repeat_complaints.png")


# CHART 3: Issue-wise repeat complaints

issue_chart = issue_summary.sort_values(
    "repeat_tickets"
)

plt.figure(figsize=(11, 6))

bars = plt.barh(
    issue_chart["issue_group"],
    issue_chart["repeat_tickets"]
)

plt.bar_label(bars, padding=3)
plt.margins(x=0.15)

plt.title("Repeat Complaints by Issue Type")
plt.xlabel("Repeat Complaints")
plt.ylabel("Issue Type")

save_chart("03_issue_repeat_complaints.png")


# CHART 4: Worst five areas vs average

plt.figure(figsize=(11, 6))

bars = plt.bar(
    worst_five["AREA"],
    worst_five["repeat_rate"]
)

plt.axhline(
    average_repeat_rate,
    linestyle="--",
    linewidth=2,
    label=f"Overall Average: {average_repeat_rate:.1f}%"
)

plt.bar_label(
    bars,
    fmt="%.1f%%",
    padding=3
)

plt.margins(y=0.15)
plt.title("Worst Five Areas vs Overall Average")
plt.xlabel("Service Area")
plt.ylabel("Repeat Complaint Rate (%)")
plt.xticks(rotation=25)
plt.legend()

save_chart("04_worst_five_vs_average.png")


# CHART 5: Potentially avoidable complaints

plt.figure(figsize=(11, 6))

bars = plt.bar(
    worst_five["AREA"],
    worst_five["excess_repeat_tickets"]
)

plt.bar_label(
    bars,
    fmt="%.1f",
    padding=3
)

plt.margins(y=0.15)
plt.title("Potentially Avoidable Repeat Complaints")
plt.xlabel("Service Area")
plt.ylabel("Estimated Annual Avoidable Repeats")
plt.xticks(rotation=25)

save_chart("05_avoidable_complaints.png")


# CHART 6: Technician visit savings

plt.figure(figsize=(10, 6))

bars = plt.bar(
    scenario_summary["Scenario"],
    scenario_summary["Monthly visits saved"]
)

plt.bar_label(
    bars,
    fmt="%.1f",
    padding=3
)

plt.margins(y=0.15)
plt.title("Estimated Monthly Technician Visits Saved")
plt.xlabel("Assumed Visit Share Scenario")
plt.ylabel("Estimated Monthly Visits")

plt.xticks(
    ticks=[0, 1, 2],
    labels=[
        "Conservative\n25%",
        "Moderate\n50%",
        "Upper estimate\n100%"
    ]
)

save_chart("06_technician_visit_savings.png")


print("\nAll six charts generated successfully.")
print("Charts location:", charts_folder.resolve())

print("\n" + "=" * 50)
print("BUSINESS RECOMMENDATIONS")
print("=" * 50)

reports_folder = Path("reports")
reports_folder.mkdir(parents=True, exist_ok=True)

top_issue = issue_summary.iloc[0]["issue_group"]

top_issue_repeats = int(
    issue_summary.iloc[0]["repeat_tickets"]
)

top_issue_rate = float(
    issue_summary.iloc[0]["repeat_rate"]
)

worst_area_names = ", ".join(
    worst_five["AREA"].astype(str)
)

estimated_monthly_visits = (
    monthly_avoidable_repeats * 0.50
)

recommendation_1 = f"""
1. IMPROVE FAULT RESOLUTION

The preliminary analysis identifies {top_issue}
as the issue with the highest repeat complaint count.

It accounts for {top_issue_repeats} repeat complaints,
with a repeat rate of {top_issue_rate:.1f}%.

Management should investigate recurring faults in
this category and introduce a resolution checklist
before closing technical tickets.

Expected benefit:
Fewer recurring complaints and improved first-time
resolution.
"""

recommendation_2 = f"""
2. PRIORITISE THE WORST FIVE SERVICE AREAS

The five areas with the highest preliminary repeat
complaint rates are:

{worst_area_names}

The overall allocated-area repeat rate is
{average_repeat_rate:.1f}%.

Management should conduct targeted technical reviews
in these areas and monitor their repeat complaint
rates against the overall benchmark.

Expected benefit:
Approximately {total_excess_repeats:.1f} potentially
avoidable repeat complaints annually, assuming these
areas match the overall average and ticket volumes
remain unchanged.
"""

recommendation_3 = f"""
3. INTRODUCE REPEAT COMPLAINT MONITORING

Introduce an alert when the same customer reports
the same issue group within seven days.

Repeated complaints should be reviewed by the
technical team to identify recurring faults.

Under the illustrative assumption that 50% of
avoidable repeats require one technician visit,
approximately {estimated_monthly_visits:.1f}
technician visits could be saved per month.

Expected benefit:
Better technician allocation and reduced
unnecessary field visits.

Actual technician visit records are required
to validate this estimate.
"""

recommendations = [
    recommendation_1,
    recommendation_2,
    recommendation_3
]

for recommendation in recommendations:
    print(recommendation)
    print("-" * 50)

report_text = (
    "CIVICPULSE - TARANG BROADBAND\n"
    "PRELIMINARY BUSINESS RECOMMENDATIONS\n"
    "November 2025 - October 2026\n"
    + "=" * 50 + "\n"
    + "\n".join(recommendations)
    + "\nLIMITATIONS\n"
    + "Results require reconciliation with the "
      "approved validation rules and central measures.\n"
    + "Technician visit savings are scenario estimates, "
      "not measured operational savings.\n"
)

recommendation_file = (
    reports_folder / "recommendations.txt"
)

recommendation_file.write_text(
    report_text,
    encoding="utf-8"
)

print("\nAll three recommendations generated.")
print("Saved to:", recommendation_file)

print("\nRECOMMENDATION GENERATION COMPLETED")

from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Image, Table, TableStyle, PageBreak,
    KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from xml.sax.saxutils import escape

print("\n" + "=" * 50)
print("GENERATING PDF FINDINGS REPORT")
print("=" * 50)

pdf_path = reports_folder / "CivicPulse_Findings_Report.pdf"

doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=A4,
    rightMargin=40,
    leftMargin=40,
    topMargin=45,
    bottomMargin=45
)

styles = getSampleStyleSheet()
styles["Title"].textColor = colors.HexColor("#17365D")
styles["Heading1"].textColor = colors.HexColor("#17365D")
styles["Heading2"].textColor = colors.HexColor("#245A81")
styles["BodyText"].fontSize = 11
styles["BodyText"].leading = 16

story = []

def heading(text):
    story.append(
        Paragraph(escape(text), styles["Heading1"])
    )
    story.append(Spacer(1, 10))

def body(text):
    story.append(
        Paragraph(escape(str(text)), styles["BodyText"])
    )
    story.append(Spacer(1, 10))

def add_chart(filename, caption):
    chart_path = charts_folder / filename

    if not chart_path.exists():
        raise FileNotFoundError(chart_path)

    img = Image(str(chart_path))

    img.drawHeight = (
        img.imageHeight / img.imageWidth
    ) * 6.8 * inch

    img.drawWidth = 6.8 * inch

    story.append(KeepTogether([
        img,
        Spacer(1, 5),
        Paragraph(
            escape(caption),
            styles["Caption"]
        ) if "Caption" in styles else
        Paragraph(
            escape(caption),
            styles["BodyText"]
        ),
        Spacer(1, 15)
    ]))

def add_table(data, widths):
    formatted = [
        [
            Paragraph(
                escape(str(value)),
                styles["BodyText"]
            )
            for value in row
        ]
        for row in data
    ]

    table = Table(
        formatted,
        colWidths=widths,
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#DCE6F1")),
        ("GRID", (0, 0), (-1, -1),
         0.5, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#F3F6FA")])
    ]))

    story.append(table)
    story.append(Spacer(1, 15))

# COVER PAGE

story.append(Spacer(1, 100))

story.append(Paragraph(
    "CIVICPULSE",
    styles["Title"]
))

story.append(Paragraph(
    "Repeat Complaint Analysis and "
    "Technician Visit Savings",
    styles["Title"]
))

story.append(Spacer(1, 30))

body("Client: Tarang Broadband Pvt. Ltd.")
body("Prepared by: Kanak Goyal")
body("Internship: LogicVeda AI")
body("Project: CivicPulse - Phase 1")
body("Reporting Period: November 2025 - October 2026")
body("Document Status: Preliminary Findings Report")
body("Confidential - Project Team and Authorised Client Only")

story.append(PageBreak())

# EXECUTIVE SUMMARY

heading("1. Executive Summary")

body(
    "This report examines repeat technical complaints "
    "received by Tarang Broadband over twelve months. "
    "The objective is to identify recurring service "
    "problems, underperforming areas and potential "
    "opportunities to reduce technician visits."
)

summary_data = [
    ["Performance Indicator", "Result"],
    ["Source records", f"{len(combined_df):,}"],
    ["Eligible tickets", f"{total_tickets:,}"],
    ["Excluded source records",
     f"{len(combined_df) - total_tickets:,}"],
    ["Repeat complaints", f"{repeat_tickets:,}"],
    ["Repeat complaint rate", f"{repeat_rate:.1f}%"],
    ["Allocated-area benchmark",
     f"{average_repeat_rate:.1f}%"],
    ["Potential annual avoidable repeats",
     f"{total_excess_repeats:.1f}"],
    ["Estimated monthly visits saved (50% scenario)",
     f"{estimated_monthly_visits:.1f}"]
]

add_table(summary_data, [320, 175])

body(
    f"The highest repeat complaint count was observed "
    f"in the issue category {top_issue}, with "
    f"{top_issue_repeats} repeat complaints."
)

# METHODOLOGY

heading("2. Methodology")

body(
    "Twelve monthly CSV files were combined and "
    "inspected for missing values, invalid dates, "
    "duplicate ticket IDs and inconsistent categories."
)

body(
    "A repeat complaint was identified when the same "
    "customer reported the same mapped issue group "
    "within seven calendar days of the previous complaint."
)

body(
    "The preliminary analysis excludes ambiguous "
    "duplicate IDs, invalid dates, missing customer IDs "
    "and records outside the six mapped technical "
    "issue categories. Original source files remain unchanged."
)

body(
    "Repeat Rate = Repeat Complaints / Eligible Tickets x 100."
)

story.append(PageBreak())

# MONTHLY ANALYSIS

heading("3. Monthly Repeat Complaint Analysis")

peak_month = monthly_repeat.loc[
    monthly_repeat["repeat_tickets"].idxmax()
]

body(
    f"The highest monthly repeat complaint count "
    f"was recorded in {peak_month['month']}, "
    f"with {int(peak_month['repeat_tickets'])} "
    f"repeat complaints."
)

add_chart(
    "01_monthly_repeat_trend.png",
    "Figure 1: Monthly repeat complaint trend."
)

# AREA ANALYSIS

heading("4. Area-wise Analysis")

top_area = allocated_areas.sort_values(
    "repeat_tickets", ascending=False
).iloc[0]

body(
    f"{top_area['AREA']} recorded the highest "
    f"repeat complaint count among allocated areas, "
    f"with {int(top_area['repeat_tickets'])} repeats."
)

add_chart(
    "02_area_repeat_complaints.png",
    "Figure 2: Top ten allocated areas by repeat complaints."
)

story.append(PageBreak())

# ISSUE ANALYSIS

heading("5. Issue-wise Analysis")

body(
    f"{top_issue} recorded {top_issue_repeats} "
    f"repeat complaints, with a repeat rate of "
    f"{top_issue_rate:.1f}%."
)

add_chart(
    "03_issue_repeat_complaints.png",
    "Figure 3: Repeat complaints by technical issue."
)

# WORST FIVE AREAS

heading("6. Worst Five Service Areas")

body(
    "The five areas were selected according to "
    "their repeat complaint rates. Their performance "
    "was compared with the weighted repeat rate "
    "across allocated service areas."
)

add_chart(
    "04_worst_five_vs_average.png",
    "Figure 4: Worst five areas compared with the average."
)

worst_table = [
    ["Area", "Tickets", "Repeats", "Rate"]
]

for _, row in worst_five.iterrows():
    worst_table.append([
        row["AREA"],
        int(row["total_tickets"]),
        int(row["repeat_tickets"]),
        f"{row['repeat_rate']:.1f}%"
    ])

add_table(worst_table, [225, 90, 90, 90])

story.append(PageBreak())

# POTENTIAL IMPROVEMENT

heading("7. Potential Improvement")

body(
    f"If the five selected areas achieved the "
    f"overall allocated-area repeat rate, approximately "
    f"{total_excess_repeats:.1f} repeat complaints "
    f"could potentially be avoided annually, "
    f"assuming unchanged ticket volumes."
)

add_chart(
    "05_avoidable_complaints.png",
    "Figure 5: Estimated annual avoidable repeat complaints."
)

# TECHNICIAN SAVINGS

heading("8. Estimated Technician Visit Savings")

body(
    "Actual technician visit records are unavailable. "
    "Three illustrative scenarios assume that 25%, "
    "50% or 100% of avoidable repeat complaints "
    "require one technician visit."
)

add_chart(
    "06_technician_visit_savings.png",
    "Figure 6: Estimated monthly technician visit savings."
)

scenario_table = [
    ["Scenario", "Visit Share", "Monthly Savings"]
]

for _, row in scenario_summary.iterrows():
    scenario_table.append([
        row["Scenario"],
        f"{row['Visit share (%)']}%",
        f"{row['Monthly visits saved']:.1f}"
    ])

add_table(scenario_table, [195, 140, 160])

story.append(PageBreak())

# RECOMMENDATIONS

heading("9. Business Recommendations")

for recommendation in recommendations:
    lines = recommendation.strip().splitlines()

    story.append(Paragraph(
        escape(lines[0]),
        styles["Heading2"]
    ))

    body(" ".join(
        line.strip()
        for line in lines[1:]
        if line.strip()
    ))

# LIMITATIONS

heading("10. Limitations")

limitations = [
    "The analysis is preliminary and requires "
    "reconciliation with the team's validated pipeline.",

    "Approved issue groups, area aliases and complete "
    "cross-channel deduplication rules must be verified.",

    "Missing customer IDs limit repeat complaint matching.",

    "Complaint history before November 2025 is unavailable.",

    "Repeat complaints indicate recurring service "
    "problems but do not independently prove that "
    "the original fault was never resolved.",

    "Technician visit savings are scenario estimates, "
    "not confirmed operational savings."
]

for limitation in limitations:
    body("- " + limitation)

# CONCLUSION

heading("11. Conclusion")

body(
    f"The preliminary analysis identified "
    f"{repeat_tickets:,} repeat complaints among "
    f"{total_tickets:,} eligible tickets. "
    f"Improving the performance of the five selected "
    f"areas could potentially avoid "
    f"{monthly_avoidable_repeats:.1f} repeat "
    f"complaints per month."
)

body(
    f"Under the illustrative 50% visit-share assumption, "
    f"this represents approximately "
    f"{estimated_monthly_visits:.1f} technician visits "
    f"saved per month. The estimate should be validated "
    f"using actual field visit records before making "
    f"operational or budget decisions."
)

def footer(canvas, doc):
    canvas.saveState()

    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.grey)

    canvas.drawString(
        40, 25,
        "CivicPulse | Confidential | Preliminary"
    )

    canvas.drawRightString(
        A4[0] - 40, 25,
        f"Page {doc.page}"
    )

    canvas.restoreState()

doc.build(
    story,
    onFirstPage=footer,
    onLaterPages=footer
)

print("\nPDF REPORT GENERATED SUCCESSFULLY")
print("Report location:", pdf_path.resolve())

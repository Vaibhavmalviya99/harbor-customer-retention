"""Workbook a reviewer can audit and a GM can edit.

Gold cells are assumptions. Everything beneath them is a formula or a
locked observation from the SQL outputs.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

NAVY = "1B3A4B"
COPPER = "C4784A"
SAND = "F7F4EF"
GOLD = "FFF3C4"
GREEN = "E5F0E8"
INK = "1B3A4B"
MUTED = "5C6F78"
WHITE = "FFFFFF"
LINE = "E4D9CC"

thin = Border(
    left=Side(style="thin", color=LINE),
    right=Side(style="thin", color=LINE),
    top=Side(style="thin", color=LINE),
    bottom=Side(style="thin", color=LINE),
)
fill_navy = PatternFill("solid", fgColor=NAVY)
fill_sand = PatternFill("solid", fgColor=SAND)
fill_gold = PatternFill("solid", fgColor=GOLD)
fill_green = PatternFill("solid", fgColor=GREEN)
fill_white = PatternFill("solid", fgColor=WHITE)
font_white = Font(name="Calibri", color=WHITE, bold=True, size=11)
font_title = Font(name="Calibri", color=NAVY, bold=True, size=18)
font_head = Font(name="Calibri", color=NAVY, bold=True, size=13)
font_body = Font(name="Calibri", color=INK, size=11)
font_muted = Font(name="Calibri", color=MUTED, italic=True, size=10)
font_input = Font(name="Calibri", color="6B4E16", bold=True, size=11)
center = Alignment(horizontal="center", vertical="center", wrap_text=True)
left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)


def _width(ws, widths: dict[str, float]) -> None:
    for col, width in widths.items():
        ws.column_dimensions[col].width = width


def _header_row(ws, row: int, labels: list[str]) -> None:
    for col, label in enumerate(labels, start=1):
        cell = ws.cell(row, col, label)
        cell.fill = fill_navy
        cell.font = font_white
        cell.alignment = center
        cell.border = thin


def _paint(cell, fmt: str | None = None) -> None:
    cell.font = font_body
    cell.border = thin
    cell.alignment = Alignment(horizontal="center", vertical="center")
    if fmt:
        cell.number_format = fmt


def _title(ws, text: str, subtitle: str) -> None:
    ws["A1"] = text
    ws["A1"].font = font_title
    ws["A2"] = subtitle
    ws["A2"].font = font_muted
    ws.row_dimensions[1].height = 24
    ws.sheet_properties.tabColor = NAVY
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_view.showGridLines = False
    ws.oddHeader.left.text = "Harbor  ·  retention case"
    ws.oddFooter.right.text = "Snapshot 1 Apr 2025"
    ws.sheet_view.zoomScale = 110


def _write_pivot(ws, frame: pd.DataFrame, row_col: str, col_col: str, value: str, start_row: int) -> int:
    pivot = frame.pivot(index=row_col, columns=col_col, values=value).sort_index()
    signups = frame.groupby(row_col)["signups"].max()
    labels = ["Cohort", "Signups"] + [f"M{int(c)}" for c in pivot.columns]
    _header_row(ws, start_row, labels)
    for i, idx in enumerate(pivot.index):
        r = start_row + 1 + i
        label = pd.Timestamp(idx).strftime("%b %Y")
        ws.cell(r, 1, label)
        _paint(ws.cell(r, 1))
        ws.cell(r, 1).alignment = left_align
        ws.cell(r, 2, int(signups.loc[idx]))
        _paint(ws.cell(r, 2), "#,##0")
        for j, col in enumerate(pivot.columns):
            val = pivot.loc[idx, col]
            cell = ws.cell(r, 3 + j, None if pd.isna(val) else float(val))
            _paint(cell, "0.0%")
        ws.row_dimensions[r].height = 18
    last_col = 2 + pivot.shape[1]
    last_row = start_row + pivot.shape[0]
    ws.conditional_formatting.add(
        f"C{start_row + 1}:{get_column_letter(last_col)}{last_row}",
        ColorScaleRule(
            start_type="num",
            start_value=0.08,
            start_color="F4E7DC",
            mid_type="num",
            mid_value=0.22,
            mid_color="7FA38A",
            end_type="num",
            end_value=0.48,
            end_color="1B3A4B",
        ),
    )
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(last_col)}{last_row}"
    ws.freeze_panes = f"C{start_row + 1}"
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(last_col)}{last_row}"
    return last_row


def build_workbook(path: Path, results: dict, calendar: pd.DataFrame, tenure: pd.DataFrame, scorecard: pd.DataFrame) -> None:
    wb = Workbook()

    cover = wb.active
    cover.title = "Cover"
    _title(cover, "Harbor retention, 2024 cohorts", "Decision workbook  ·  snapshot 1 Apr 2025  ·  synthetic marketplace data")
    _width(cover, {"A": 38, "B": 28, "C": 78})
    cover.merge_cells("A1:C1")
    cover.merge_cells("A2:C2")

    facts = [
        ("Primary sample", f"{results['primary_n']:,} customers with a first completed job by day 10"),
        ("90-day churn, no second job within 14 days", results["churn_no"]),
        ("90-day churn, second job within 14 days", results["churn_yes"]),
        ("Unadjusted risk ratio", results["rr"]),
        ("Unadjusted risk difference", results["rd"]),
        ("Adjusted risk difference", results["model"]["churn_reduction"]),
        ("Signups with no completed job in 30 days", results["not_activated"]),
        ("Program eligible per year", results["program"]["eligible"]),
        ("Where to edit assumptions", "Impact sheet, gold cells"),
    ]
    _header_row(cover, 4, ["Item", "Value", "Note"])
    notes = [
        "Denominator for the churn comparison. Not all signups.",
        "No completed booking on days 31–90 after signup.",
        "Same outcome. The second job itself sits before day 31, so it is not inside the outcome.",
        "Churn without an early second job, divided by churn with one. 95% interval is in the memo.",
        "Absolute gap. This is the number to plan against. The ratio inflates when one rate is small.",
        "Logistic model, average marginal effect, holding channel, city, and first category.",
        "Activation leak. The day-10 program never sees these customers.",
        "Cleaning, beauty, tutoring, outside Phoenix, still one completed job on day 10.",
        "Gold cells recalculate net contribution, break-even lift, and customers retained.",
    ]
    for i, ((label, value), note) in enumerate(zip(facts, notes)):
        r = 5 + i
        cover.cell(r, 1, label).font = font_body
        cover.cell(r, 1).alignment = left_align
        cover.cell(r, 1).fill = fill_sand
        cell = cover.cell(r, 2, value)
        cell.font = Font(name="Calibri", color=NAVY, bold=True, size=12)
        cell.alignment = center
        if isinstance(value, float) and value <= 1:
            cell.number_format = "0.0%"
        elif isinstance(value, float):
            cell.number_format = "0.00"
        elif isinstance(value, int):
            cell.number_format = "#,##0"
        cover.cell(r, 3, note).font = font_muted
        cover.cell(r, 3).alignment = left_align
        cover.row_dimensions[r].height = 32
    cover.row_dimensions[15].height = 48
    cover["A16"] = (
        "Read the memo before changing a gold cell. The observational gap is not an estimate of what a message will cause. "
        "Causal share is the haircut for that fact."
    )
    cover["A16"].font = font_muted
    cover.merge_cells("A16:C16")
    cover.oddHeader.left.text = "Harbor"
    cover.print_title_rows = "1:2"
    cover.page_setup.orientation = "landscape"

    definitions = wb.create_sheet("Definitions")
    _title(definitions, "Definitions", "Fixed before the segment ranking. Other cuts are descriptive.")
    _width(definitions, {"A": 34, "B": 100})
    rows = [
        ("Snapshot", "1 Apr 2025. Last service date allowed is 31 Mar 2025."),
        ("Population", "48,000 signups from 1 Jan 2024 through 31 Dec 2024."),
        ("Completed booking", "status = completed. Cancelled and no-show rows are not retention."),
        ("Cohort", "Calendar month of signup_date."),
        ("Calendar retention", "Share of the cohort with at least one completed booking in that calendar month. Blank if the month is not over."),
        ("Tenure retention", "Share with a completed booking in days [30k, 30k+30). A period is kept only when the last signup in the cohort has finished it."),
        ("Activated", "At least one completed booking on days 0–30."),
        ("Primary sample", "First completed booking on day 0–10. Every one of these customers has a full day-14 window inside days 0–30."),
        ("Early repeat", "Second completed booking within 14 days of the first (date difference ≤ 14)."),
        ("90-day churn", "No completed booking on days 31–90. Reported on the primary sample, not on raw signups."),
        ("Eligible for the program", "Primary sample, category in cleaning / beauty / tutoring, city is not Phoenix, no second completed booking by day 10."),
        ("Contribution", "take_amount − promo_amount on completed jobs. Take is 18% of what the customer paid. Harbor funds the promo."),
        ("Days 31–365 value", "Same contribution, longer window, signups through 31 Mar 2024 only. They are the ones with a full year of follow-up."),
    ]
    _header_row(definitions, 4, ["Term", "Meaning"])
    for i, (term, meaning) in enumerate(rows):
        r = 5 + i
        definitions.cell(r, 1, term).font = Font(name="Calibri", color=NAVY, bold=True, size=11)
        definitions.cell(r, 1).alignment = left_align
        definitions.cell(r, 1).fill = fill_sand
        definitions.cell(r, 2, meaning).font = font_body
        definitions.cell(r, 2).alignment = left_align
        definitions.row_dimensions[r].height = 32
    definitions.page_setup.orientation = "landscape"
    definitions.page_setup.fitToPage = True
    definitions.page_setup.fitToWidth = 1
    definitions.page_setup.fitToHeight = 1

    cal = wb.create_sheet("Cohort calendar")
    _title(cal, "Calendar cohort retention", "Each cell is completed-booking retention. Color is the rate. Blank means the month is not over yet.")
    _width(cal, {get_column_letter(i): 11 for i in range(1, 20)})
    cal.column_dimensions["A"].width = 16
    cal.column_dimensions["B"].width = 12
    _write_pivot(cal, calendar, "cohort_month", "month_index", "logo_retention", 4)
    cal["A18"] = "M0 is the signup month. A customer who signs up on the 28th has almost no time to book inside M0, so use the tenure sheet for the decay shape."
    cal["A18"].font = font_muted
    cal.merge_cells("A18:L18")
    cal.page_setup.orientation = "landscape"
    cal.page_setup.fitToPage = True
    cal.page_setup.fitToWidth = 1
    cal.page_setup.fitToHeight = 1
    cal.page_setup.paperSize = cal.PAPERSIZE_TABLOID
    cal.print_title_rows = "1:4"
    cal.page_setup.horizontalCentered = True
    cal.sheet_view.zoomScale = 120

    ten = wb.create_sheet("Cohort tenure")
    _title(ten, "Tenure cohort retention", "Period k is days 30k through 30k+29 after signup. This is the decay curve, without stub-month noise.")
    _width(ten, {get_column_letter(i): 11 for i in range(1, 20)})
    ten.column_dimensions["A"].width = 16
    ten.column_dimensions["B"].width = 12
    _write_pivot(ten, tenure, "cohort_month", "tenure_period", "logo_retention", 4)
    ten["A18"] = "Period 0 and period 1 are mature for every 2024 cohort. Later columns drop the youngest cohorts. Do not read the bottom-right as a change in mix without checking which cohorts remain."
    ten["A18"].font = font_muted
    ten.merge_cells("A18:L18")
    ten.page_setup.orientation = "landscape"
    ten.page_setup.fitToPage = True
    ten.page_setup.fitToWidth = 1
    ten.page_setup.fitToHeight = 1
    ten.page_setup.paperSize = ten.PAPERSIZE_TABLOID
    ten.print_title_rows = "1:4"

    score = wb.create_sheet("Scorecard")
    _title(score, "Segment scorecard", "90-day churn inside the primary sample, plus activation on all signups. These are different denominators.")
    _width(score, {"A": 32, "B": 46, "C": 14, "D": 16, "E": 14, "F": 16, "G": 16})
    _header_row(score, 4, ["Family", "Segment", "Users", "Churned or not activated", "Rate", "Wilson low", "Wilson high"])
    ordered = scorecard.sort_values(["segment_family", "churn_rate"], ascending=[True, False])
    from stats import wilson

    for i, row in enumerate(ordered.itertuples(index=False)):
        r = 5 + i
        k = float(row.churned_users)
        n = float(row.users)
        lo, hi = wilson(k, n)
        values = [row.segment_family, row.segment, int(n), int(k), k / n, lo, hi]
        formats = [None, None, "#,##0", "#,##0", "0.0%", "0.0%", "0.0%"]
        for c, (val, fmt) in enumerate(zip(values, formats), start=1):
            cell = score.cell(r, c, val)
            _paint(cell, fmt)
            if c <= 2:
                cell.alignment = left_align
        if row.segment_family == "early_repeat":
            for c in range(1, 8):
                score.cell(r, c).fill = fill_green
    score.auto_filter.ref = f"A4:G{4 + len(ordered)}"
    score.freeze_panes = "A5"
    score.auto_filter.ref = f"A4:G{4 + len(ordered)}"
    note_row = 6 + len(ordered)
    score.cell(note_row, 1, "Green rows are the primary contrast. Activation rows use 'rate' as the share who never completed a job in 30 days. Do not compare that rate with 90-day churn.")
    score.cell(note_row, 1).font = font_muted
    score.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=7)
    score.page_setup.orientation = "landscape"
    score.page_setup.fitToPage = True
    score.page_setup.fitToWidth = 1
    score.page_setup.fitToHeight = 1
    score.page_setup.paperSize = score.PAPERSIZE_TABLOID
    score.print_title_rows = "1:4"
    score.page_setup.paperSize = score.PAPERSIZE_TABLOID

    impact = wb.create_sheet("Impact")
    _title(impact, "Day-10 program math", "Gold cells are assumptions. Net contribution updates when you edit them.")
    _width(impact, {"A": 62, "B": 18, "C": 18, "D": 18, "E": 18, "F": 18, "G": 18, "H": 22})
    impact["A4"] = "OBSERVED, FROM THE SQL"
    impact["A4"].font = font_head
    observed = [
        (5, "Eligible customers in 2024 (cadence, ex-Phoenix, one job at day 10)", results["program"]["eligible"], "#,##0"),
        (6, "Natural rebook rate on days 11–14, among those eligible", results["program"]["natural_late"], "0.0%"),
        (7, "Adjusted contribution gap, days 31–365 ($ per customer)", results["program"]["cm_gap_365"], '"$"#,##0.00'),
        (8, "Adjusted contribution gap, days 31–90 ($ per customer)", results["program"]["cm_gap_90"], '"$"#,##0.00'),
        (9, "Adjusted 90-day churn gap (early repeat lowers churn by)", results["program"]["churn_reduction"], "0.0%"),
    ]
    for row, label, value, fmt in observed:
        impact.cell(row, 1, label).font = font_body
        cell = impact.cell(row, 2, value)
        cell.font = Font(name="Calibri", color=NAVY, bold=True, size=12)
        cell.number_format = fmt
        cell.fill = fill_sand
        cell.border = thin
        cell.alignment = center

    impact["A11"] = "ASSUMPTIONS — EDIT THE GOLD CELLS"
    impact["A11"].font = font_head
    impact["A12"] = "Value window (type 365 or 90)"
    impact["B12"] = 365
    impact["A13"] = "Incremental rebook rate caused by the program"
    impact["B13"] = 0.04
    impact["A14"] = "Share of the adjusted gap treated as causal"
    impact["B14"] = 0.50
    impact["A15"] = "Credit amount ($ , 0 for a reminder only)"
    impact["B15"] = 0
    impact["A16"] = "Share of day-11-to-14 bookers who redeem"
    impact["B16"] = 0.70
    impact["A17"] = "Message cost per eligible customer ($)"
    impact["B17"] = 0.04
    for row in range(12, 18):
        impact.cell(row, 1).font = font_body
        cell = impact.cell(row, 2)
        cell.fill = fill_gold
        cell.font = font_input
        cell.border = thin
        cell.alignment = center
    impact["B13"].number_format = "0.0%"
    impact["B14"].number_format = "0.0%"
    impact["B15"].number_format = '"$"#,##0.00'
    impact["B16"].number_format = "0.0%"
    impact["B17"].number_format = '"$"#,##0.00'
    impact["B12"].number_format = "0"
    dv = DataValidation(type="list", formula1='"365,90"', allow_blank=False)
    dv.add(impact["B12"])
    impact.add_data_validation(dv)

    impact["A19"] = "RESULTS — FORMULAS"
    impact["A19"].font = font_head
    formulas = [
        (20, "Value gap used", '=IF(B12=90,B8,B7)', '"$"#,##0.00'),
        (21, "Incremental contribution per year", "=B5*B13*B20*B14", '"$"#,##0'),
        (22, "Customers who avoid 90-day churn", "=B5*B13*B9*B14", "#,##0.0"),
        (23, "Credits redeemed", "=B5*(B6+B13)*B16", "#,##0"),
        (24, "Program cost per year", "=B23*B15+B5*B17", '"$"#,##0'),
        (25, "Net contribution per year", "=B21-B24", '"$"#,##0'),
        (26, "Benefit / cost", '=IF(B24=0,"—",B21/B24)', "0.00"),
        (27, "Break-even incremental rebook rate", '=IF(B20*B14-B16*B15<=0,"none",(B6*B16*B15+B17)/(B20*B14-B16*B15))', "0.0%"),
    ]
    for row, label, formula, fmt in formulas:
        impact.cell(row, 1, label).font = font_body
        cell = impact.cell(row, 2, formula)
        cell.font = Font(name="Calibri", color=NAVY, bold=True, size=12)
        cell.number_format = fmt
        cell.border = thin
        cell.alignment = center
        cell.fill = fill_green
    impact.row_dimensions[28].height = 36
    impact["A29"] = (
        "Break-even is the incremental rebook rate that sets net contribution to zero. "
        "It is 'none' when the causal value of one extra second booking is below the credit paid out on that booking. "
        "People who would have rebooked on days 11–14 still redeem, and that cost is in the formula."
    )
    impact["A29"].font = font_muted
    impact.merge_cells("A29:H29")

    impact["A31"] = "PLANNING CASES"
    impact["A31"].font = font_head
    impact["A32"] = "Case"
    headers = ["Reminder low", "Reminder base", "Credit low", "Credit base", "Credit high"]
    lifts = [0.02, 0.04, 0.06, 0.08, 0.12]
    causals = [0.50, 0.50, 0.25, 0.50, 0.75]
    credits = [0, 0, 10, 10, 10]
    for col, header in enumerate(headers, start=2):
        cell = impact.cell(32, col, header)
        cell.fill = fill_navy
        cell.font = font_white
        cell.alignment = center
    impact["A32"].fill = fill_navy
    impact["A32"].font = font_white
    labels_row = [
        (33, "Incremental rebook rate", lifts, "0.0%"),
        (34, "Causal share", causals, "0.0%"),
        (35, "Credit $", credits, '"$"#,##0'),
    ]
    for row, label, values, fmt in labels_row:
        impact.cell(row, 1, label).font = font_body
        for col, value in enumerate(values, start=2):
            cell = impact.cell(row, col, value)
            cell.number_format = fmt
            cell.font = font_input
            cell.fill = fill_gold
            cell.border = thin
            cell.alignment = center
    # Formulas relative to each column, value gap locked to the 365-day observed gap in $B$7.
    derived = [
        (36, "Benefit / year", "=$B$5*{c}33*$B$7*{c}34"),
        (37, "Cost / year", "=($B$5*($B$6+{c}33)*$B$16*{c}35+$B$5*$B$17)"),
        (38, "Net / year", "={c}36-{c}37"),
        (39, "Customers kept through day 90", "=$B$5*{c}33*$B$9*{c}34"),
    ]
    for row, label, template in derived:
        impact.cell(row, 1, label).font = font_body
        for col in range(2, 7):
            letter = get_column_letter(col)
            cell = impact.cell(row, col, template.format(c=letter))
            cell.font = Font(name="Calibri", color=NAVY, size=11)
            cell.border = thin
            cell.alignment = center
            cell.number_format = "0.0" if row == 39 else '"$"#,##0'
            cell.fill = fill_green
    impact["A41"] = (
        "Planning cases all use the days 31–365 contribution gap. The gold block above can switch that to the 60-day gap. "
        "Redemption and message cost for the cases sit in B16 and B17."
    )
    impact["A41"].font = font_muted
    impact.merge_cells("A41:G41")
    impact.freeze_panes = "A4"
    impact.page_setup.orientation = "landscape"
    impact.page_setup.fitToPage = True
    impact.page_setup.fitToWidth = 1
    impact.page_setup.fitToHeight = 1
    impact.page_setup.paperSize = impact.PAPERSIZE_TABLOID
    impact.sheet_view.zoomScale = 110
    impact.oddHeader.left.text = "Harbor impact model"
    impact.print_options.horizontalCentered = True

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)

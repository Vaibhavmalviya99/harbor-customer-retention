"""Regenerate Harbor, run the SQL, and write the memo, workbook, and charts.

Run from anywhere:

    python analysis/run_all.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))

from compute import build_results  # noqa: E402
from data.generate_harbor import SEED, generate  # noqa: E402
from excel_report import build_workbook  # noqa: E402
from figures import category_churn_chart, cohort_heatmap, tenure_chart  # noqa: E402
from memo import render_html, render_markdown  # noqa: E402

SQL = [
    "02_cohort_calendar.sql",
    "03_cohort_tenure.sql",
    "04_segment_scorecard.sql",
    "05_early_repeat_strata.sql",
    "06_program_base.sql",
    "07_definition_checks.sql",
    "08_fulfillment.sql",
    "09_value_window.sql",
]


def _clean(obj):
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        x = float(obj)
        if np.isnan(x):
            return None
        return x
    if isinstance(obj, float) and np.isnan(obj):
        return None
    if isinstance(obj, pd.Timestamp):
        return obj.date().isoformat()
    return obj


def _check(results: dict, spine: pd.DataFrame, program_base: pd.DataFrame) -> None:
    assert results["n_users"] == 48_000
    assert results["checks"]["overlap"] == 0
    assert results["churn_yes"] < results["churn_no"]
    assert 0 < results["early_rate"] < 1
    primary = spine[spine["primary_sample"].astype(bool)]
    assert int(primary["days_to_first"].max()) <= 10
    early = primary[primary["early_repeat"].astype(bool)]
    assert int(early["days_first_to_second"].max()) <= 14
    second_day = (
        pd.to_datetime(early["second_service_date"]) - pd.to_datetime(early["signup_date"])
    ).dt.days
    assert int(second_day.max()) <= 24
    tenure = {row["period"]: row["retention"] for row in results["tenure_pooled"]}
    assert tenure[0] > tenure[1] + 0.10
    january = [row["retention"] for row in results["january_tenure"] if row["period"] >= 1]
    for earlier, later in zip(january, january[1:]):
        assert later <= earlier + 0.015, (earlier, later)
    for row in results["tenure_pooled"] + results["calendar_pooled"]:
        assert 0 <= row["retention"] <= 1
    sql_eligible = int(
        program_base.loc[
            (program_base["category_group"] == "cadence") & (~program_base["phoenix"].astype(bool)),
            "eligible_day10",
        ].sum()
    )
    assert abs(sql_eligible - results["program"]["eligible"]) <= 2, (sql_eligible, results["program"]["eligible"])


def main() -> None:
    out = ROOT / "outputs"
    tables = out / "tables"
    figures = out / "figures"
    for folder in (tables, figures):
        folder.mkdir(parents=True, exist_ok=True)

    generate(ROOT, seed=SEED)
    con = duckdb.connect()
    con.execute(f"CREATE TABLE users AS SELECT * FROM read_parquet('{(ROOT / 'data' / 'raw' / 'users.parquet').as_posix()}')")
    con.execute(
        f"CREATE TABLE bookings AS SELECT * FROM read_parquet('{(ROOT / 'data' / 'raw' / 'bookings.parquet').as_posix()}')"
    )
    spine_sql = (ROOT / "sql" / "01_customer_spine.sql").read_text()
    con.execute(f"CREATE TABLE spine AS {spine_sql}")
    spine = con.execute("SELECT * FROM spine").fetchdf()
    spine.to_csv(tables / "customer_spine.csv", index=False)

    frames = {"spine": spine}
    names = {
        "02_cohort_calendar.sql": "calendar",
        "03_cohort_tenure.sql": "tenure",
        "04_segment_scorecard.sql": "scorecard",
        "05_early_repeat_strata.sql": "strata",
        "06_program_base.sql": "program_base",
        "07_definition_checks.sql": "checks",
        "08_fulfillment.sql": "fulfillment",
        "09_value_window.sql": "value",
    }
    for filename in SQL:
        frame = con.execute((ROOT / "sql" / filename).read_text()).fetchdf()
        frame.to_csv(tables / f"{names[filename]}.csv", index=False)
        frames[names[filename]] = frame

    results = build_results(con, frames)
    _check(results, spine, frames["program_base"])
    payload = _clean(results)
    (out / "results.json").write_text(json.dumps(payload, indent=2))

    tenure_chart(frames["tenure"], figures / "tenure_retention.png")
    cohort_heatmap(frames["calendar"], figures / "cohort_heatmap.png")
    category_churn_chart(payload["categories"], figures / "category_churn.png")

    markdown = render_markdown(payload)
    (ROOT / "REPORT.md").write_text(markdown)
    (out / "harbor_brief.html").write_text(render_html(markdown, ROOT))
    build_workbook(
        out / "harbor_retention.xlsx",
        payload,
        frames["calendar"],
        frames["tenure"],
        frames["scorecard"],
    )

    program = payload["program"]
    print(f"users={payload['n_users']:,} bookings={payload['n_bookings']:,}")
    print(
        f"primary={payload['primary_n']:,}  churn {payload['churn_yes']:.1%} vs {payload['churn_no']:.1%}  "
        f"RR {payload['rr']:.2f}  RD {payload['rd']:.1%}  adj RD {payload['model']['churn_reduction']:.1%}"
    )
    print(
        f"program eligible={program['eligible']:,}  natural {program['natural_late']:.1%}  "
        f"gap90 ${program['cm_gap_90']:.2f}  gap365 ${program['cm_gap_365']:.2f}"
    )
    print(f"wrote REPORT.md, outputs/harbor_retention.xlsx, outputs/harbor_brief.html")


if __name__ == "__main__":
    main()

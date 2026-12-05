# Harbor — retention and churn

A decision memo for a fictional home-services marketplace. Signups from 2024, services observed through 31 March 2025. The data is synthetic. Every number in the memo is computed from the SQL, and the generator parameters are not inputs to those estimates.

## Finding

Among 20,900 customers who finished a first job within 10 days of signup:

- 90-day churn was **14.7%** if they finished a second job within 14 days of the first (7,255 customers).
- 90-day churn was **42.7%** if they did not (13,645 customers).
- That is **2.9×** (95% interval 2.7–3.1), an absolute gap of **28.0 percentage points**.
- Holding channel, city, and first category constant, the gap is **22.4 percentage points**. Standardization on the same factors gives 21.8.

**Recommendation.** Send a day-10 reminder to cleaning, beauty, and tutoring customers outside Phoenix who still have one completed job. At a 4 percentage point lift and a 50% causal share, that reminder is worth about **$27,000** a year if the contribution gap lasts a year, and about **$6,000** if you count only days 31–90.

Put a **$10 credit** in a side arm, not in the default. It breaks even at a **1.9%** incremental rebook rate on the year-long gap, and at **14.5%** on the 60-day gap. The base planning lift of 8 points clears the first bar and misses the second. Scale the credit only when the test clears the 60-day bar, or after that cohort has been watched for a year.

56% of signups never complete a job in 30 days. In Phoenix that is 73%, against 50% in Seattle. The reminder never sees them. Phoenix is a fulfillment problem: fewer attempts, and fewer of those attempts complete.

The write-up is [REPORT.md](REPORT.md). The same memo as a single HTML file is [outputs/harbor_brief.html](outputs/harbor_brief.html). The workbook with the cohort grids and the editable impact model is [outputs/harbor_retention.xlsx](outputs/harbor_retention.xlsx).

## Reproduce

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python analysis/run_all.py
```

Seed 7. The script rewrites the memo, the HTML, the workbook, the charts, and `outputs/tables/`.

## Layout

| Path | What it is |
| --- | --- |
| `sql/` | Spine, calendar cohorts, tenure cohorts, scorecard, strata, program base rates, definition checks, fulfillment, value windows |
| `analysis/` | Intervals, logistic adjustment, charts, Excel, memo |
| `data/generate_harbor.py` | Synthetic customers and bookings |
| `docs/methodology.md` | Windows, adjustment, what the dollar model claims |
| `docs/dgp.md` | Mechanisms in the generator, which the memo is not allowed to read |
| `docs/data_dictionary.md` | Columns |
| `outputs/` | Tables, figures, workbook, HTML, `results.json` |

## Definitions

90-day churn means no completed booking on days 31–90 after signup. The comparison sample is limited to customers whose first completed job was on day 0–10, so a second job within 14 days ends before the outcome window starts. The build checks that overlap and fails if it is not zero. Cancelled and no-show rows are not retention.

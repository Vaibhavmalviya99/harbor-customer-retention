"""Decision memo. Every figure in here comes from `results`, not from the generator."""

from __future__ import annotations

import base64
from pathlib import Path


def pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"


def pp(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f} percentage points"


def money(x: float) -> str:
    sign = "−" if x < 0 else ""
    return f"{sign}${abs(x):,.0f}"


def num(x: float) -> str:
    return f"{x:,.0f}"


def _city(row: dict, key: str) -> str:
    return str(row[key])


def render_markdown(r: dict) -> str:
    p = r["program"]
    pilot = r["pilot"]
    ten = {row["period"]: row for row in r["tenure_pooled"]}
    jan = {row["period"]: row["retention"] for row in r["january_tenure"]}
    jan_year = jan.get(12, jan[max(jan)])
    ful = sorted(r["fulfillment"], key=lambda row: row["activation_rate_30d"])
    worst, best = ful[0], ful[-1]
    channels = r["by_channel"]
    rr_lo_ch = min(channels, key=lambda row: row["rr"])
    rr_hi_ch = max(channels, key=lambda row: row["rr"])
    act = sorted(r["channels_activation"], key=lambda row: row["not_activated"], reverse=True)
    devices = r["devices"]
    device_spread = max(d["churn"] for d in devices) - min(d["churn"] for d in devices)
    pay = {row["segment"]: row for row in r["payments"]}
    cats = sorted(r["categories"], key=lambda row: row["category"])
    scenarios = {row["name"]: row for row in r["scenarios"]}
    reminder = scenarios["Reminder, base"]
    reminder_floor = scenarios["Reminder, using only the 60-day gap"]
    credit = scenarios["$10 credit, base"]
    credit_floor = scenarios["$10 credit, base, 60-day gap only"]
    model = r["model"]
    be = r["break_even_credit_365"]
    be90 = r["break_even_credit_90"]
    be_clause = (
        "On a year of contribution, no rebook lift pays for a $10 credit."
        if be is None
        else f"On a year of contribution, a $10 credit breaks even at an incremental rebook rate of {pct(be)}."
    )
    be90_clause = (
        "On days 31–90 alone, no rebook lift pays for it."
        if be90 is None
        else f"On days 31–90 alone, it breaks even at {pct(be90)}."
    )
    checks = r["checks"]
    added = int(checks["naive_n"] - checks["primary_n"])

    cat_lines = [
        "| Category | Customers | Rebook within 14 days | Churn if they do | Churn if they do not | Gap | Contribution, days 31–90 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in cats:
        cat_lines.append(
            "| {category} | {users:,} | {early} | {yes} | {no} | {gap} | {cm_yes} vs {cm_no} |".format(
                category=row["category"],
                users=row["users"],
                early=pct(row["early_rate"]),
                yes=pct(row["churn_yes"]),
                no=pct(row["churn_no"]),
                gap=pp(row["rd"]),
                cm_yes=money(row["cm_yes"]),
                cm_no=money(row["cm_no"]),
            )
        )

    city_lines = [
        "| City | Signups | Share who attempt a booking | First attempt completed | Activated in 30 days | Median days to first completed job |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in sorted(r["fulfillment"], key=lambda item: item["activation_rate_30d"]):
        city_lines.append(
            "| {city} | {signups:,.0f} | {attempt} | {complete} | {act} | {days:.0f} |".format(
                city=row["city"],
                signups=row["signups"],
                attempt=pct(row["attempt_rate"]),
                complete=pct(row["first_attempt_complete_rate"]),
                act=pct(row["activation_rate_30d"]),
                days=row["median_days_to_first_completed"],
            )
        )

    scenario_lines = [
        "| Case | Lift | Causal share | Credit | Benefit / year | Cost / year | Net / year | Customers kept |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    order = [
        "Reminder, conservative",
        "Reminder, base",
        "Reminder, using only the 60-day gap",
        "$10 credit, low",
        "$10 credit, base",
        "$10 credit, high",
        "$10 credit, base, 60-day gap only",
    ]
    for name in order:
        row = scenarios[name]
        scenario_lines.append(
            "| {name} | {lift} | {causal} | {credit} | {benefit} | {cost} | {net} | {kept:.0f} |".format(
                name=name,
                lift=pct(row["lift"]),
                causal=pct(row["causal_share"]),
                credit=money(row["credit"]),
                benefit=money(row["benefit"]),
                cost=money(row["cost"]),
                net=money(row["net"]),
                kept=row["retained_customers"],
            )
        )

    return f"""# A second booking within 14 days is where Harbor's retention breaks

**To:** GM, Marketplace
**From:** Growth analytics
**Date:** 2 April 2025
**Snapshot:** services through 31 March 2025
**Data:** 2024 signups, synthetic, seeded, documented in `docs/dgp.md`

## Decision

Among {num(r['primary_n'])} customers who completed a first job by day 10, those who completed a second job within 14 days had a 90-day churn rate of **{pct(r['churn_yes'])}**. Those who did not had a 90-day churn rate of **{pct(r['churn_no'])}**. That is **{r['rr']:.1f}×** ({r['rr_lo']:.1f}–{r['rr_hi']:.1f}), and an absolute gap of **{pp(r['rd'])}** ({pp(r['rd_lo'])} to {pp(r['rd_hi'])}).

Holding acquisition channel, city, and first category constant, the gap is **{pp(model['churn_reduction'])}** (bootstrap interval {pp(model['churn_reduction_lo'])} to {pp(model['churn_reduction_hi'])}). Direct standardization on the same factors gives **{pp(r['std_rd'])}**, on {pct(r['std_coverage'], 0)} of the sample. The two adjustments agree.

Ship a day-10 reminder to cleaning, beauty, and tutoring customers outside {_city(worst, 'city')} who still have one completed job. A lift of 4 percentage points, with half the adjusted gap treated as causal, is worth **{money(reminder['net'])}** a year if the contribution gap lasts a year, and **{money(reminder_floor['net'])}** if you count only days 31–90.

Put a $10 credit in a side arm. {be_clause} {be90_clause} The planning lift of 8 percentage points clears the year-one bar and misses the 60-day bar. Scale the credit only when the test itself clears the 60-day bar, or after the tested cohort has been watched out to a year.

The reminder does not touch the larger leak. **{pct(r['not_activated'], 0)}** of signups never complete a job in the first 30 days. In {_city(worst, 'city')} that share is **{pct(1 - worst['activation_rate_30d'], 0)}**, against **{pct(1 - best['activation_rate_30d'], 0)}** in {_city(best, 'city')}. Those customers never reach a day-10 trigger.

## What was measured

| Term | Definition |
| --- | --- |
| 90-day churn | No completed booking on days 31–90 after signup |
| Primary sample | First completed booking on day 0–10, so the whole 14-day rebook window ends before day 31 |
| Early repeat | Second completed booking within 14 days of the first |
| Contribution | 18% of what the customer paid, minus a Harbor-funded promo |
| Eligible customer | Primary sample, category in cleaning / beauty / tutoring, city other than {_city(worst, 'city')}, still one completed job at the end of day 10 |

Cancelled and no-show rows are not activity. Counting them would put month-1 retention at {pct(checks['month1_any_status'])} instead of {pct(checks['month1_completed'])}.

The primary sample has **{int(checks['overlap'])}** early second bookings inside the outcome window. Widening the first-job cut from day 10 to day 30 adds {added:,} customers. Almost every completed first job already happens inside 10 days, so the loose cut and the tight cut tell the same story ({pct(checks['naive_churn_early'])} vs {pct(checks['naive_churn_not'])} on the loose cut).

## Cohorts

Tenure retention, signup-weighted, every cohort mature:

- Days 0–29: **{pct(ten[0]['retention'])}** of signups complete a job ({ten[0]['cohorts']} cohorts).
- Days 30–59: **{pct(ten[1]['retention'])}**.
- Days 60–89: **{pct(ten[2]['retention'])}**.

The curve then thins slowly. The January 2024 cohort, the one with a full year in view, is at **{pct(jan_year)}** in days 360–389. Calendar-month cohorts show the same shape, with month 0 at {pct(r['calendar_pooled'][0]['retention'])} and month 1 at {pct(r['calendar_pooled'][1]['retention'])}. Month 0 is a stub for anyone who signed up late in the month, which is why the tenure view is the one to trust for the shape and the calendar view is the one finance will ask for.

![Tenure retention](outputs/figures/tenure_retention.png)

![Calendar cohorts](outputs/figures/cohort_heatmap.png)

Half the loss is people who never get a completed job. The next slice is people who get one job and do not come back. After day 60 the decline is gradual. A program aimed at month 6 is late.

## The 14-day cut

| | Customers | 90-day churn | 95% interval | Jobs on days 31–90 | Contribution on days 31–90 |
| --- | ---: | ---: | --- | ---: | ---: |
| Second booking within 14 days | {num(r['n_yes'])} | {pct(r['churn_yes'])} | {pct(r['churn_yes_lo'])}–{pct(r['churn_yes_hi'])} | {r['jobs_yes']:.2f} | {money(r['cm_yes'])} |
| No second booking in that window | {num(r['n_no'])} | {pct(r['churn_no'])} | {pct(r['churn_no_lo'])}–{pct(r['churn_no_hi'])} | {r['jobs_no']:.2f} | {money(r['cm_no'])} |

Early rebook rate in this sample: **{pct(r['early_rate'])}**.

The adjusted odds ratio for 90-day churn, early versus not, is **{model['or']:.2f}** (95% interval {model['or_lo']:.2f}–{model['or_hi']:.2f}), from a logistic model with channel, city, and first category. Below 1 means the early-rebook group has lower odds of churn.

The gap is positive in every channel, from **{rr_lo_ch['rr']:.1f}×** on {rr_lo_ch['channel'].replace('_', ' ')} to **{rr_hi_ch['rr']:.1f}×** on {rr_hi_ch['channel'].replace('_', ' ')}.

A customer with one completed job in the first 30 days churns at {pct(r['bookings_1']['churn'])}. A customer with two or more churns at {pct(r['bookings_2']['churn'])}. That 30-day count is the lagging version of the same fact. The 14-day cut is the one still open when a message can go out.

![Churn by category](outputs/figures/category_churn.png)

{chr(10).join(cat_lines)}

Cleaning, beauty, and tutoring are jobs a customer can plausibly book again inside two weeks, and the contribution gap is widest there. Appliance repair rebooks inside 14 days only {pct(next(c['early_rate'] for c in cats if c['category']=='appliance'))} of the time, and both groups churn hard ({pct(next(c['churn_yes'] for c in cats if c['category']=='appliance'))} and {pct(next(c['churn_no'] for c in cats if c['category']=='appliance'))}). Handyman looks the same, at a slightly higher rebook rate. A four-day credit is a poor fit for a broken appliance. Those categories want a later maintenance note, and they are outside this program.

## What else was checked

Pay-later churns at {pct(pay['pay_later']['churn'])} in the raw cut. Wallet churns at {pct(pay['wallet']['churn'])}. Card sits at {pct(pay['card']['churn'])}, Apple Pay at {pct(pay['apple_pay']['churn'])}. Adjusted for channel, city, and category, the pay-later odds ratio versus card is **{r['payment_model']['pay_later']['or']:.2f}** ({r['payment_model']['pay_later']['or_lo']:.2f}–{r['payment_model']['pay_later']['or_hi']:.2f}). The association survives the mix. It is still a small lever beside the adjusted early-rebook gap of {pp(model['churn_reduction'])}, and a day-10 message does not change the tender a customer already used. Treat payment as a checkout question, separate from this program.

A promo on the first booking churns at {pct(r['promo_yes']['churn'])}, against {pct(r['promo_no']['churn'])} with no promo. Adjusted odds ratio **{r['payment_model']['promo']['or']:.2f}** ({r['payment_model']['promo']['or_lo']:.2f}–{r['payment_model']['promo']['or_hi']:.2f}). Signup device spans {pp(device_spread)} from the lowest-churn device to the highest.

{act[0]['channel'].replace('_', ' ').capitalize()} is the channel that fails activation most often, at {pct(act[0]['not_activated'])} with no completed job in 30 days. {act[-1]['channel'].replace('_', ' ').capitalize()} fails least often, at {pct(act[-1]['not_activated'])}. Channel mix belongs in acquisition, next to the Phoenix supply problem. It does not replace the day-10 reminder for people already served.

## Activation and supply

{chr(10).join(city_lines)}

{_city(worst, 'city')} customers attempt a booking less often ({pct(worst['attempt_rate'])} versus {pct(best['attempt_rate'])} in {_city(best, 'city')}), and the attempts they do make are completed less often ({pct(worst['first_attempt_complete_rate'])} versus {pct(best['first_attempt_complete_rate'])}). Median time to a completed job is {worst['median_days_to_first_completed']:.0f} days, against {best['median_days_to_first_completed']:.0f} in {_city(best, 'city')}. Speed is similar. Completion is not.

This warehouse has no match time, no unfilled request, and no pro-side utilization. The first-attempt failure rate is a proxy. The next measurement for ops is fill rate and cancellation reason in {_city(worst, 'city')}. Until completion there moves toward the other cities, a retention credit spends on a problem it cannot see.

## The money

Eligible population in 2024: **{num(p['eligible'])}** customers, about {p['eligible'] / 12:,.0f} a month. Of them, **{pct(p['natural_late'])}** rebook on days 11–14 with no program. That rate is the wasted-credit base. Anyone who would have rebooked anyway can still redeem.

On the program population, the adjusted 90-day churn gap is **{pp(p['churn_reduction'])}** (interval {pp(p['churn_reduction_lo'])} to {pp(p['churn_reduction_hi'])}). The adjusted contribution gap is **{money(p['cm_gap_90'])}** over days 31–90 (all cohorts) and **{money(p['cm_gap_365'])}** over days 31–365 (signups through 31 March 2024, n = {p['q1_n']:,}).

Planning assumptions, labeled as assumptions:

- Causal share 50% in the base case. The other half is treated as latent intent a message will not create. Low case 25%, high case 75%.
- Reminder lift of 4 percentage points in the base case, 2 in the conservative case. Credit lift of 8 percentage points in the base case.
- Credit $10, redeemed by 70% of customers who book on days 11–14, including natural rebookers.
- Message cost $0.04 per eligible customer.
- The year-one gap is the value used in the base cases. The 60-day gap is the floor that does not depend on the first quarter.

{chr(10).join(scenario_lines)}

The base reminder produces **{money(reminder['benefit'])}** of year-one contribution against **{money(reminder['cost'])}** of message cost. The "customers kept" column is a different count: people who avoid 90-day churn under the same lift and causal share. It is not the headcount you multiply to get the dollars. The dollars are extra contribution.

The base credit produces **{money(credit['benefit'])}** against **{money(credit['cost'])}** on the year-one gap, net **{money(credit['net'])}**. The same credit on the 60-day gap nets **{money(credit_floor['net'])}**. {be_clause} {be90_clause} The year-one gap uses {p['q1_n']:,} customers who signed up through 31 March 2024. The 60-day gap uses every 2024 cohort. Take the 60-day break-even into the test. Treat the year-one number as the upside if those extra jobs keep showing up.

The workbook's Impact sheet recomputes benefit, cost, and break-even when the gold cells change.

These are small dollars next to a year of signups. That is the point of sizing it. The program is a precise bet on a defined segment, and the test budget should match a decision of this size.

## Pilot

Randomize eligible customers into three arms: holdout, reminder, reminder plus a $10 credit that expires at the end of day 14.

Primary metric: a second completed booking by day 14. Baseline, from the natural day-11-to-14 rate, is {pct(pilot['baseline_rebook'])}. A 6 percentage point lift needs **{pilot['per_arm']:,}** customers per arm at 80% power and a two-sided 5% test. Three arms need about **{pilot['weeks']:.0f} weeks** of eligible volume outside {_city(worst, 'city')} (about {pilot['per_week']:.0f} eligible customers a week).

That sample is the reminder decision. The reminder breaks even well below a 1 percentage point lift, so a lift large enough to see is a lift worth sending. 90-day churn on the same sample can detect about **{pp(pilot['churn_mde'])}** off a {pct(pilot['eligible_churn'])} baseline. Read it when it matures. Decide the creative on the day-14 rebook.

Scale rule, registered now:

- Keep the reminder if it beats the holdout by 3 percentage points or more on the day-14 rebook.
- Scale the credit if the lift clears the 60-day break-even ({pct(be90) if be90 is not None else "the 60-day bar"}) and days 31–90 contribution in the test covers at least 1.5× the credit cost.
- If the lift lands between the year-one break-even and the 60-day break-even, hold the credit and read that cohort's contribution out to day 365 before a rollout. That is the band where the answer depends on the habit lasting.
- Stop the credit if the lift misses the year-one break-even. Stop the reminder if it misses 3 percentage points. A larger credit does not repair a message nobody acts on.

## What would change the decision

A test in which day-14 rebooking moves and days 31–90 contribution does not. That would mean the observational gap was selection, and the causal share belongs near zero.

First-attempt completion in {_city(worst, 'city')} rising to the other cities. The city then belongs in the reminder.

A natural 14-day rebook rate in handyman or appliance near the cadence categories. The offer would then fit the job. Today it does not.

## Reproduce

From the project root, `python analysis/run_all.py` regenerates the data (seed 7), runs the SQL in `sql/`, and rewrites this memo, the workbook, and the charts. The memo reads only those outputs. Generator parameters are in `docs/dgp.md` and are not inputs to the estimates above.
"""


def render_html(markdown: str, root: Path) -> str:
    """A small subset of markdown, enough for this memo, with charts inlined."""
    lines = markdown.splitlines()
    html: list[str] = []
    i = 0
    in_ul = False
    in_table = False

    def close_ul() -> None:
        nonlocal in_ul
        if in_ul:
            html.append("</ul>")
            in_ul = False

    def close_table() -> None:
        nonlocal in_table
        if in_table:
            html.append("</tbody></table>")
            in_table = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].replace("|", "").strip()) <= set("-: "):
            close_ul()
            if not in_table:
                html.append("<table><thead><tr>")
                for cell in [c.strip() for c in line.strip("|").split("|")]:
                    html.append(f"<th>{_inline(cell)}</th>")
                html.append("</tr></thead><tbody>")
                in_table = True
                i += 2
                continue
        if in_table:
            if line.startswith("|"):
                html.append("<tr>")
                for cell in [c.strip() for c in line.strip("|").split("|")]:
                    html.append(f"<td>{_inline(cell)}</td>")
                html.append("</tr>")
                i += 1
                continue
            close_table()
        if line.startswith("# "):
            close_ul()
            html.append(f"<h1>{_inline(line[2:])}</h1>")
        elif line.startswith("## "):
            close_ul()
            html.append(f"<h2>{_inline(line[3:])}</h2>")
        elif line.startswith("![") and "](" in line:
            close_ul()
            alt = line.split("](", 1)[0][2:]
            rel = line.split("](", 1)[1].rstrip(")")
            src = _embed(root / rel)
            html.append(f'<figure><img alt="{alt}" src="{src}"><figcaption>{alt}</figcaption></figure>')
        elif line.startswith("- "):
            if not in_ul:
                html.append("<ul>")
                in_ul = True
            html.append(f"<li>{_inline(line[2:])}</li>")
        elif line.strip() == "":
            close_ul()
        else:
            close_ul()
            html.append(f"<p>{_inline(line)}</p>")
        i += 1
    close_ul()
    close_table()
    body = "\n".join(html)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Harbor retention memo</title>
<style>
  :root {{ color-scheme: light; }}
  body {{
    margin: 0; background: #f3efe8; color: #1b3a4b;
    font: 18px/1.55 Iowan Old Style, Palatino, Palatino Linotype, Georgia, serif;
  }}
  main {{ max-width: 760px; margin: 0 auto; padding: 48px 24px 80px; background: #fbfaf7; }}
  h1 {{ font-size: 34px; line-height: 1.15; font-weight: 600; letter-spacing: -0.02em; margin: 0 0 12px; }}
  h2 {{ font-size: 22px; line-height: 1.25; margin: 36px 0 8px; font-weight: 600; }}
  p, li {{ margin: 8px 0; }}
  strong {{ font-weight: 650; }}
  table {{ width: 100%; border-collapse: collapse; margin: 14px 0 18px; font: 14px/1.4 Avenir Next, Avenir, Helvetica, sans-serif; }}
  th {{ text-align: left; background: #1b3a4b; color: white; padding: 6px 8px; font-weight: 600; }}
  td {{ padding: 6px 8px; border-bottom: 1px solid #e4d9cc; vertical-align: top; }}
  td:nth-child(n+2), th:nth-child(n+2) {{ text-align: right; }}
  figure {{ margin: 18px 0; }}
  img {{ width: 100%; height: auto; }}
  figcaption {{ font: 12px/1.4 Avenir Next, Helvetica, sans-serif; color: #5c6f78; margin-top: 4px; }}
  ul {{ padding-left: 1.2em; }}
  @media print {{
    body {{ background: white; }}
    main {{ max-width: none; }}
  }}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def _inline(text: str) -> str:
    out = []
    parts = text.split("**")
    for i, part in enumerate(parts):
        escaped = (
            part.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        out.append(f"<strong>{escaped}</strong>" if i % 2 else escaped)
    return "".join(out)


def _embed(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"

# A second booking within 14 days is where Harbor's retention breaks

**To:** GM, Marketplace
**From:** Growth analytics
**Date:** 2 April 2025
**Snapshot:** services through 31 March 2025
**Data:** 2024 signups, synthetic, seeded, documented in `docs/dgp.md`

## Decision

Among 20,900 customers who completed a first job by day 10, those who completed a second job within 14 days had a 90-day churn rate of **14.7%**. Those who did not had a 90-day churn rate of **42.7%**. That is **2.9×** (2.7–3.1), and an absolute gap of **28.0 percentage points** (26.8 percentage points to 29.1 percentage points).

Holding acquisition channel, city, and first category constant, the gap is **22.4 percentage points** (bootstrap interval 21.3 percentage points to 23.8 percentage points). Direct standardization on the same factors gives **21.8 percentage points**, on 80% of the sample. The two adjustments agree.

Ship a day-10 reminder to cleaning, beauty, and tutoring customers outside Phoenix who still have one completed job. A lift of 4 percentage points, with half the adjusted gap treated as causal, is worth **$26,644** a year if the contribution gap lasts a year, and **$5,646** if you count only days 31–90.

Put a $10 credit in a side arm. On a year of contribution, a $10 credit breaks even at an incremental rebook rate of 1.9%. On days 31–90 alone, it breaks even at 14.5%. The planning lift of 8 percentage points clears the year-one bar and misses the 60-day bar. Scale the credit only when the test itself clears the 60-day bar, or after the tested cohort has been watched out to a year.

The reminder does not touch the larger leak. **56%** of signups never complete a job in the first 30 days. In Phoenix that share is **73%**, against **50%** in Seattle. Those customers never reach a day-10 trigger.

## What was measured

| Term | Definition |
| --- | --- |
| 90-day churn | No completed booking on days 31–90 after signup |
| Primary sample | First completed booking on day 0–10, so the whole 14-day rebook window ends before day 31 |
| Early repeat | Second completed booking within 14 days of the first |
| Contribution | 18% of what the customer paid, minus a Harbor-funded promo |
| Eligible customer | Primary sample, category in cleaning / beauty / tutoring, city other than Phoenix, still one completed job at the end of day 10 |

Cancelled and no-show rows are not activity. Counting them would put month-1 retention at 20.6% instead of 19.8%.

The primary sample has **0** early second bookings inside the outcome window. Widening the first-job cut from day 10 to day 30 adds 102 customers. Almost every completed first job already happens inside 10 days, so the loose cut and the tight cut tell the same story (14.7% vs 42.8% on the loose cut).

## Cohorts

Tenure retention, signup-weighted, every cohort mature:

- Days 0–29: **43.8%** of signups complete a job (12 cohorts).
- Days 30–59: **20.6%**.
- Days 60–89: **20.1%**.

The curve then thins slowly. The January 2024 cohort, the one with a full year in view, is at **13.9%** in days 360–389. Calendar-month cohorts show the same shape, with month 0 at 39.8% and month 1 at 19.8%. Month 0 is a stub for anyone who signed up late in the month, which is why the tenure view is the one to trust for the shape and the calendar view is the one finance will ask for.

![Tenure retention](outputs/figures/tenure_retention.png)

![Calendar cohorts](outputs/figures/cohort_heatmap.png)

Half the loss is people who never get a completed job. The next slice is people who get one job and do not come back. After day 60 the decline is gradual. A program aimed at month 6 is late.

## The 14-day cut

| | Customers | 90-day churn | 95% interval | Jobs on days 31–90 | Contribution on days 31–90 |
| --- | ---: | ---: | --- | ---: | ---: |
| Second booking within 14 days | 7,255 | 14.7% | 13.9%–15.6% | 2.60 | $49 |
| No second booking in that window | 13,645 | 42.7% | 41.9%–43.6% | 0.97 | $19 |

Early rebook rate in this sample: **34.7%**.

The adjusted odds ratio for 90-day churn, early versus not, is **0.27** (95% interval 0.25–0.29), from a logistic model with channel, city, and first category. Below 1 means the early-rebook group has lower odds of churn.

The gap is positive in every channel, from **2.3×** on partner to **3.4×** on referral.

A customer with one completed job in the first 30 days churns at 42.8%. A customer with two or more churns at 16.4%. That 30-day count is the lagging version of the same fact. The 14-day cut is the one still open when a message can go out.

![Churn by category](outputs/figures/category_churn.png)

| Category | Customers | Rebook within 14 days | Churn if they do | Churn if they do not | Gap | Contribution, days 31–90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| appliance | 2,028 | 21.0% | 53.4% | 74.3% | 20.9 percentage points | $24 vs $11 |
| beauty | 4,543 | 35.4% | 14.9% | 38.4% | 23.5 percentage points | $33 vs $15 |
| cleaning | 7,197 | 40.9% | 4.8% | 25.3% | 20.5 percentage points | $74 vs $31 |
| handyman | 3,664 | 24.7% | 38.9% | 62.2% | 23.3 percentage points | $32 vs $14 |
| tutoring | 3,468 | 39.6% | 7.9% | 34.3% | 26.3 percentage points | $35 vs $14 |

Cleaning, beauty, and tutoring are jobs a customer can plausibly book again inside two weeks, and the contribution gap is widest there. Appliance repair rebooks inside 14 days only 21.0% of the time, and both groups churn hard (53.4% and 74.3%). Handyman looks the same, at a slightly higher rebook rate. A four-day credit is a poor fit for a broken appliance. Those categories want a later maintenance note, and they are outside this program.

## What else was checked

Pay-later churns at 40.4% in the raw cut. Wallet churns at 28.5%. Card sits at 33.6%, Apple Pay at 31.8%. Adjusted for channel, city, and category, the pay-later odds ratio versus card is **1.30** (1.19–1.44). The association survives the mix. It is still a small lever beside the adjusted early-rebook gap of 22.4 percentage points, and a day-10 message does not change the tender a customer already used. Treat payment as a checkout question, separate from this program.

A promo on the first booking churns at 35.0%, against 32.7% with no promo. Adjusted odds ratio **0.92** (0.84–1.02). Signup device spans 2.2 percentage points from the lowest-churn device to the highest.

Paid social is the channel that fails activation most often, at 71.0% with no completed job in 30 days. Referral fails least often, at 40.1%. Channel mix belongs in acquisition, next to the Phoenix supply problem. It does not replace the day-10 reminder for people already served.

## Activation and supply

| City | Signups | Share who attempt a booking | First attempt completed | Activated in 30 days | Median days to first completed job |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phoenix | 5,338 | 40.3% | 66.4% | 26.8% | 4 |
| Miami | 5,840 | 49.6% | 81.6% | 40.5% | 3 |
| Atlanta | 5,772 | 51.8% | 84.1% | 43.6% | 2 |
| Chicago | 7,603 | 53.5% | 84.8% | 45.3% | 2 |
| Denver | 5,481 | 53.6% | 86.9% | 46.6% | 2 |
| Boston | 5,159 | 54.7% | 86.1% | 47.1% | 2 |
| Austin | 6,699 | 54.7% | 87.1% | 47.6% | 2 |
| Seattle | 6,108 | 56.7% | 88.7% | 50.3% | 2 |

Phoenix customers attempt a booking less often (40.3% versus 56.7% in Seattle), and the attempts they do make are completed less often (66.4% versus 88.7%). Median time to a completed job is 4 days, against 2 in Seattle. Speed is similar. Completion is not.

This warehouse has no match time, no unfilled request, and no pro-side utilization. The first-attempt failure rate is a proxy. The next measurement for ops is fill rate and cancellation reason in Phoenix. Until completion there moves toward the other cities, a retention credit spends on a problem it cannot see.

## The money

Eligible population in 2024: **10,237** customers, about 853 a month. Of them, **15.6%** rebook on days 11–14 with no program. That rate is the wasted-credit base. Anyone who would have rebooked anyway can still redeem.

On the program population, the adjusted 90-day churn gap is **21.7 percentage points** (interval 20.7 percentage points to 22.9 percentage points). The adjusted contribution gap is **$30** over days 31–90 (all cohorts) and **$132** over days 31–365 (signups through 31 March 2024, n = 3,515).

Planning assumptions, labeled as assumptions:

- Causal share 50% in the base case. The other half is treated as latent intent a message will not create. Low case 25%, high case 75%.
- Reminder lift of 4 percentage points in the base case, 2 in the conservative case. Credit lift of 8 percentage points in the base case.
- Credit $10, redeemed by 70% of customers who book on days 11–14, including natural rebookers.
- Message cost $0.04 per eligible customer.
- The year-one gap is the value used in the base cases. The 60-day gap is the floor that does not depend on the first quarter.

| Case | Lift | Causal share | Credit | Benefit / year | Cost / year | Net / year | Customers kept |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Reminder, conservative | 2.0% | 50.0% | $0 | $13,527 | $409 | $13,117 | 22 |
| Reminder, base | 4.0% | 50.0% | $0 | $27,053 | $409 | $26,644 | 45 |
| Reminder, using only the 60-day gap | 4.0% | 50.0% | $0 | $6,056 | $409 | $5,646 | 45 |
| $10 credit, low | 6.0% | 25.0% | $10 | $20,290 | $15,867 | $4,423 | 33 |
| $10 credit, base | 8.0% | 50.0% | $10 | $54,107 | $17,300 | $36,807 | 89 |
| $10 credit, high | 12.0% | 75.0% | $10 | $121,740 | $20,167 | $101,574 | 200 |
| $10 credit, base, 60-day gap only | 8.0% | 50.0% | $10 | $12,111 | $17,300 | −$5,189 | 89 |

The base reminder produces **$27,053** of year-one contribution against **$409** of message cost. The "customers kept" column is a different count: people who avoid 90-day churn under the same lift and causal share. It is not the headcount you multiply to get the dollars. The dollars are extra contribution.

The base credit produces **$54,107** against **$17,300** on the year-one gap, net **$36,807**. The same credit on the 60-day gap nets **−$5,189**. On a year of contribution, a $10 credit breaks even at an incremental rebook rate of 1.9%. On days 31–90 alone, it breaks even at 14.5%. The year-one gap uses 3,515 customers who signed up through 31 March 2024. The 60-day gap uses every 2024 cohort. Take the 60-day break-even into the test. Treat the year-one number as the upside if those extra jobs keep showing up.

The workbook's Impact sheet recomputes benefit, cost, and break-even when the gold cells change.

These are small dollars next to a year of signups. That is the point of sizing it. The program is a precise bet on a defined segment, and the test budget should match a decision of this size.

## Pilot

Randomize eligible customers into three arms: holdout, reminder, reminder plus a $10 credit that expires at the end of day 14.

Primary metric: a second completed booking by day 14. Baseline, from the natural day-11-to-14 rate, is 15.6%. A 6 percentage point lift needs **656** customers per arm at 80% power and a two-sided 5% test. Three arms need about **10 weeks** of eligible volume outside Phoenix (about 197 eligible customers a week).

That sample is the reminder decision. The reminder breaks even well below a 1 percentage point lift, so a lift large enough to see is a lift worth sending. 90-day churn on the same sample can detect about **7.1 percentage points** off a 27.2% baseline. Read it when it matures. Decide the creative on the day-14 rebook.

Scale rule, registered now:

- Keep the reminder if it beats the holdout by 3 percentage points or more on the day-14 rebook.
- Scale the credit if the lift clears the 60-day break-even (14.5%) and days 31–90 contribution in the test covers at least 1.5× the credit cost.
- If the lift lands between the year-one break-even and the 60-day break-even, hold the credit and read that cohort's contribution out to day 365 before a rollout. That is the band where the answer depends on the habit lasting.
- Stop the credit if the lift misses the year-one break-even. Stop the reminder if it misses 3 percentage points. A larger credit does not repair a message nobody acts on.

## What would change the decision

A test in which day-14 rebooking moves and days 31–90 contribution does not. That would mean the observational gap was selection, and the causal share belongs near zero.

First-attempt completion in Phoenix rising to the other cities. The city then belongs in the reminder.

A natural 14-day rebook rate in handyman or appliance near the cadence categories. The offer would then fit the job. Today it does not.

## Reproduce

From the project root, `python analysis/run_all.py` regenerates the data (seed 7), runs the SQL in `sql/`, and rewrites this memo, the workbook, and the charts. The memo reads only those outputs. Generator parameters are in `docs/dgp.md` and are not inputs to the estimates above.

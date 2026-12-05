# Methodology

The primary contrast was chosen because it is an action, not because it won a search. On the morning after day 10, Harbor can still message a customer who has one completed job. A second job by day 14 is the outcome that message can change. Other cuts (city, channel, payment, device, promo, category) are descriptive. They are there so a louder raw gap does not get mistaken for the lever.

## Windows

Time is measured from `signup_date`.

- **Activated:** at least one completed booking on days 0–30.
- **Primary sample:** first completed booking on days 0–10. The 14-day rebook window then ends on or before day 24, which is before the outcome window opens.
- **Early repeat:** the second completed booking falls within 14 days of the first (`date_diff <= 14`).
- **90-day churn:** no completed booking on days 31–90.
- **Eligible for the program:** primary sample, first category in cleaning, beauty, or tutoring, city other than Phoenix, and no second completed booking on or before day 10.

Every 2024 signup has 90 days of follow-up by 31 March 2025. Signups through 31 March 2024 have 365 days. The year-one contribution gap uses only that slice. The 60-day gap uses everyone.

Cohort cells are omitted when the period is not finished. They are not filled with zero. Calendar maturity is "the calendar month has ended before 1 April 2025." Tenure maturity is "the last signup in that cohort has lived through the 30-day period by 31 March 2025."

## Why the outcome starts on day 31

If the second booking that defines the segment is also allowed to count as the later activity, the churn gap is partly mechanical. Restricting the sample to a first job by day 10 makes that overlap impossible. `sql/07_definition_checks.sql` counts any overlap and stops the build if the count is not zero.

A looser cut, first job any time in 30 days, is reported as a check. In this dataset almost every completed first job already happens by day 10, so the loose cut adds very few people. The check is still the right one to keep. A slower marketplace would need it.

## Adjustment

Customers who rebook in two weeks were already more likely to stay. Channel, city, and category are observed and are in the model. Intent is not.

Two summaries are reported side by side:

- Average marginal effect from a logistic regression of 90-day churn on early repeat, with drop-one dummies for channel, city, and category. The interval is a 250-draw bootstrap.
- Direct standardization of the same contrast across channel × city × category, dropping strata with fewer than 20 customers on either arm, weighted by the stratum's share of covered customers.

The contribution gap uses the same covariates in a linear model. The early-repeat coefficient is the adjusted dollar gap.

Payment method and the first-booking promo are estimated in a separate logistic model so their odds can be read after the mix is held constant. They are not in the primary model. Putting a collider or a mediator in the primary adjustment would answer a different question.

## What the impact math does and does not claim

The program formulas are in the Impact sheet and in `analysis/stats.py` (`program_math`).

Benefit per year = eligible customers × incremental rebook rate × adjusted contribution gap × causal share.

Cost per year = eligible × (natural day-11-to-14 rebook rate + incremental rate) × redemption × credit + eligible × message cost.

The natural rebook rate is observed. The incremental rate, the causal share, the credit, the redemption, and the message cost are assumptions, colored gold in the workbook. Causal share is the explicit haircut for unmeasured intent. A value of 50% means: plan as if half the adjusted gap would remain if a message created the second booking, and as if the other half would not, because those customers were going to stay or leave anyway.

Break-even solves benefit = cost for the incremental rebook rate. If the causal value of one extra second booking is below the credit paid on that booking, the cell says the break-even does not exist.

The pilot's primary metric is the day-14 rebook, which the message can move quickly. 90-day churn is secondary and, at the sample size powered for a 6 point rebook lift, can only detect a large churn effect. Sample size is a two-proportion calculation, two-sided 5%, 80% power.

## Cohort views

The calendar triangle is the operating report. The tenure curve is the shape. Month 0 of a calendar cohort is short for customers who signed up on the 28th. Tenure period 0 is always 30 days. Quote tenure for "how fast it falls." Quote the calendar sheet when the question is "how did the March cohort look in June."

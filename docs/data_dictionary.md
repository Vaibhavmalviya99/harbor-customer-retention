# Data dictionary

Synthetic tables for Harbor, a fictional home-services marketplace. Eight cities, calendar year 2024 for signups, services observed through 31 March 2025. Snapshot date for every query is 1 April 2025.

There is no personal data. Identifiers are `U000001` and `B0000001`.

## users

One row per signup.

| Column | Meaning |
| --- | --- |
| user_id | Stable identifier |
| signup_date | Date the customer created an account, from 1 Jan 2024 through 31 Dec 2024 |
| city | Home market. Bookings happen in this city |
| acquisition_channel | organic, referral, paid_search, paid_social, partner |
| signup_device | ios, android, web. Generated with no effect on behavior |

## bookings

One row per booking attempt, including jobs that did not complete.

| Column | Meaning |
| --- | --- |
| booking_id | Stable identifier. Order within a user for "nth completed job" is service_date, then booking_id |
| user_id | Foreign key to users |
| created_date | Date the customer booked. On or before service_date |
| service_date | Scheduled date. For completed jobs this is the day the job was delivered |
| status | completed, cancelled, or no_show. Retention uses completed only |
| city | Market of the job. Equal to the customer's city in this dataset |
| category | cleaning, beauty, tutoring, handyman, appliance |
| payment_method | card, apple_pay, wallet, pay_later. Drawn once per customer and reused |
| list_amount | Price before promo |
| promo_amount | Harbor-funded discount. Non-zero only on a customer's first completed job, and only sometimes |
| gross_amount | What the customer paid: list minus promo |
| take_amount | Harbor revenue. 18% of gross_amount on completed jobs, otherwise 0 |
| contribution_amount | take_amount minus promo_amount on completed jobs, otherwise 0. Promo is funded by Harbor, so a discounted first job can contribute little or less than zero |

## How the analysis tables relate

`sql/01_customer_spine.sql` builds one row per user. Later queries read that spine. Column definitions for the analysis, including the 14-day window and the 90-day outcome, live in `docs/methodology.md` and on the Definitions sheet of the workbook.

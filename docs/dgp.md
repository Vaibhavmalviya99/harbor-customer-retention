# How the synthetic data was built

Harbor is not a real company. `data/generate_harbor.py` builds 48,000 signups and their bookings with seed 7. Rerun `python analysis/run_all.py` and the tables, the memo, and the workbook change together. The memo is not allowed to read the parameters below. It reads the SQL outputs.

The generator puts five mechanisms in the tables. An analysis that is working will recover the shape of them and will refuse the ones that are only mix.

1. **Habit, separate from intent.** Some customers complete a second job soon after the first. After day 30 their booking intensity is higher than customers with the same intent who did not. The early window and the later window do not share bookings, so a careful outcome definition can see the association without counting the second job as the outcome.

2. **Intent confounds the raw rates.** Channel shifts intent. Intent shifts activation, the chance of an early second job, payment choice, and later bookings. A raw pay-later gap should shrink once channel, city, and category are held constant.

3. **Phoenix is a thin market.** Fewer customers attempt a booking, and a smaller share of attempts complete. The penalty is on fulfillment, not on a long wait. Median days to a completed job stay short.

4. **Promos do not change behavior.** Paid social receives more first-job promos. Any raw promo gap should look like channel mix.

5. **Device does nothing.** iOS, Android, and web are assigned and then ignored.

Categories differ on purpose. Cleaning, beauty, and tutoring can recur inside two weeks. Handyman and appliance work recur less, and a second job inside 14 days is uncommon. Prices, a flat 18% take rate, and Harbor-funded promos are there so contribution is a real margin, not a renamed booking count.

Signup dates cover the leap year 2024. Services stop on 31 March 2025. That is why every 2024 signup has a 90-day outcome and only signups through 31 March 2024 have a 365-day outcome.

If you change the seed or the parameters, the checks in `analysis/run_all.py` still require the logical properties: no overlap between the early-repeat flag and the outcome window, retention between 0 and 1, and a lower 90-day churn rate in the early-repeat group. They do not freeze the multiple.

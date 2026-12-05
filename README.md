# Product analytics starter kit: tracking plan → SQL → funnel and retention

A product analytics setup for a fictional grocery delivery app, built end to end: write the
tracking plan, check the raw data against it, clean it, and then answer the questions a product
team asks every week. Where do people drop out? Did the last release break anything? Who
stays, and what do they do early on?

All data is **synthetic**. Two bugs and some normal data mess were planted on purpose (listed
below) so the checks have something real to catch.

## The problem

Product teams usually get dashboards before they get definitions. Then the numbers disagree,
a renamed event looks like a business collapse, and a broken release is found weeks later in a
retro. This kit does it in the other order:

1. **Tracking plan** ([tracking-plan/](tracking-plan/)): every event, when exactly it fires, its required properties, an owner, plus written metric definitions.
2. **Data-quality checks** (`sql/01`): compare the raw events with the plan before anyone builds a chart.
3. **One clean table** (`sql/02`): duplicates removed, names fixed, users and orders derived from it.
4. **Analysis** (`sql/03` to `sql/06`): funnel, a release incident, cohort retention, an activation metric.
5. **A note for the PM** ([findings/pm_note.md](findings/pm_note.md)): what it means and what to do.

## Stack

Python 3 (pandas, NumPy, matplotlib), SQLite (plain SQL files, no ORM) and pytest.
No paid tools are needed, and it runs locally in under a minute.

## How to run

```bash
pip install -r requirements.txt
python3 generate_data.py     # ~567k events -> data/events.csv
python3 run_sql.py           # runs sql/*.sql in order -> results/*.csv + results/results.md
python3 make_charts.py       # results -> charts/*.png
python3 -m pytest -q         # checks below
```

## Results

| | |
|---|---|
| ![Funnel](charts/01_funnel.png) | ![Payment incident](charts/02_payment_success_weekly.png) |
| ![iOS tracking bug](charts/03_ios_tracking_bug.png) | ![Activation](charts/05_activation.png) |
| ![Cohort retention](charts/04_cohort_retention.png) | ![Retention by channel](charts/06_retention_by_channel.png) |

- **Funnel:** 20% of sessions end in an order. The biggest drop is product view → cart (45%).
- **Release incident:** Android 4.2.0 broke PayPal (33% success vs 93%). The cost was about 886 orders (≈ €41k, an upper bound), and new-user activation on Android fell from 10.9% to 7.0%.
- **Tracking bug:** iOS 4.2.0 renamed `order_completed`. Without the check, iOS orders would have looked like they fell to zero.
- **Activation:** users with 2+ orders in their first 14 days are mostly still ordering a month later (66 to 79%, vs 16% with none). About 10% of new users get there.
- **Channels:** week-8 retention is 20% for referral and 6% for paid social.

The full tables are in [results/results.md](results/results.md).

## How the output was checked

- **The checks must find what was planted.** `tests/test_checks.py` asserts that the incident query flags exactly Android 4.2.0 + PayPal (and no other combination), and that the clean table has no duplicates, no unknown event names and no events without a user.
- **Cleaning must not lose orders.** A test compares orders after cleaning with distinct order IDs in the raw data. This test caught a real bug in the first version of the generator: every order had the same ID.
- **No unfinished weeks.** Cohorts only show weeks that ended before the data cut-off, and a test enforces this. Otherwise recent cohorts look like they churned.
- **Sanity:** the funnel must only go down, and retention must rise with early orders.
- **Charts are checked by eye** for overlapping labels before each commit. Every chart names the SQL file it comes from.

## What was planted (so you can judge the method, not the data)

| Planted in `generate_data.py` | Found by |
|---|---|
| Android 4.2.0 breaks PayPal (15 Sep to 3 Nov) | `04_payment_incident.sql` |
| iOS 4.2.0 sends `Order Completed` | `01_data_quality.sql` |
| 1.5% of events re-sent with the same `event_id` | `01_data_quality.sql` |
| Some events lose their `user_id`; some web orders have no value | `01_data_quality.sql` |
| Hidden user "fit" by channel, a habit from each order, a 14-day first-order voucher | `05` and `06` |

The activation finding is partly built in (orders build a habit) and partly a correlation
(high-fit users order more *and* stay longer). The PM note says that an A/B test is needed
to separate the two. That is the honest answer with real data too.

## Files

```
tracking-plan/   tracking_plan.csv (machine-readable) + tracking_plan.md (rules, metric definitions)
sql/             01_data_quality · 02_clean_events · 03_funnel · 04_payment_incident · 05_cohort_retention · 06_activation
results/         one CSV per query + results.md
charts/          PNGs drawn by make_charts.py
findings/        pm_note.md
tests/           test_checks.py
```

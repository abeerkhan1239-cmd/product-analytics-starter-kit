# What I would tell the PM

**To:** Korbly product leads (fictional app) · **Data:** 1 Jun to 30 Nov 2026, 9,000 signups, 92,793 sessions
**Note:** synthetic data. The two bugs below were planted on purpose so the method has something real to find.

## 1. Android PayPal was broken for seven weeks, and nothing alerted us

- After Android 4.2.0 shipped on 15 Sep, PayPal payments on Android succeeded **33%** of the time instead of **93%**. Error: `PAYPAL_REDIRECT_TIMEOUT`. Every other platform, version and payment method stayed above 92%.
- Estimated cost: **886 lost orders, about €41k** in basket value. This is an upper bound, because some people probably retried with a card.
- It also hurt new users. Android signups during the bug reached the activation line (see 3) **7.0%** of the time, against **10.9%** before. iOS stayed level (9.8% → 11.0%).
- 4.2.1 fixed it on 3 Nov. The real problem is that we only see this in a retro.

**Ask:** a daily alert on payment success by platform × app version × payment method. If any combination with 50+ payments falls below 85% for two days running, it goes to the Checkout squad. And roll out releases in stages (10% → 50% → 100%) with this check as the gate.

## 2. A tracking bug almost told us iOS orders had collapsed

- iOS 4.2.0 sent `Order Completed` instead of `order_completed`. A dashboard counting only the plan's name would have shown iOS orders falling from about 415 a week to **0** by October. In reality they grew.
- The daily data-quality check (`sql/01_data_quality.sql`) catches this on day one: it flags any event name that is not in the tracking plan, along with the release it came from.
- The same check also found 8,483 retried duplicate events, 1,458 events with no user and 47 web orders with no value. All of them are handled in `sql/02_clean_events.sql`.

**Ask:** run the tracking-plan check before release on the staging build, and block the release when an event is not in the plan.

## 3. Proposed activation metric: 2 orders in the first 14 days

| Orders in first 14 days | Users | Still ordering in weeks 5 to 8 |
|---|---|---|
| 0 | 58% | 16% |
| 1 | 31% | 40% |
| 2 | 7% | 66% |
| 3+ | 4% | 79% |

- At 2 orders, most users are still ordering a month later. Only about **10%** of each weekly cohort gets there today.
- This number shows up 14 days after signup, so the team can move it and see the result long before retention does.
- **Caveat:** users who order twice may simply be people who like the service anyway. To know whether *pushing* a second order causes retention, test it: offer a second-order voucher to half of new users and compare week-8 retention.

## 4. Paid social brings the most users and keeps the fewest

Week-8 order retention: referral **20%**, organic **14%**, search ads **11%**, paid social **6%**. Paid social brings in 35% of signups.

**Ask (to marketing):** judge channels on cost per *activated* user, not cost per signup.

## What I would look at next

- The biggest funnel drop is product view → cart (45%). Before changing anything, split browsing sessions from shopping sessions. A lot of the "drop" may be people checking prices.
- Week 0 includes the signup session, which inflates week-0 retention. Keep that in mind when reading the cohort chart.

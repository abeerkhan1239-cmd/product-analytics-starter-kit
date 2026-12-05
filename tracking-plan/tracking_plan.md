# Tracking plan: Korbly grocery app (fictional)

Korbly is a made-up grocery delivery app in Berlin with an iOS app, an Android app and a website.
This plan is the contract between product, engineering and analytics: it says which events exist,
when exactly they fire, which properties they must carry and who owns them. The machine-readable
version is [tracking_plan.csv](tracking_plan.csv). The data-quality SQL checks the real data against it.

## Naming rules

- Event names are `object_action` in lower snake case, past tense: `order_completed`, not `Order Completed` or `completeOrder`.
- Property names are lower snake case. Money is in euros as a number (`order_value: 42.80`), never a string.
- An event fires when the thing has **actually happened** (server confirmed), not when a button was tapped. The one exception is `payment_submitted`, which marks the tap on Pay so we can see failures after it.
- Every event carries `event_id` (unique, used to remove retries), `user_id`, `timestamp`, `platform` and `app_version`.

## Events

| Event | Fires when | Required properties | Owner |
|---|---|---|---|
| `user_signed_up` | Server confirms the account | `signup_channel`, `platform` | Growth PM |
| `app_opened` | App comes to the foreground, or web page loads after 30 min idle | `session_id`, `app_version` | Core App PM |
| `product_viewed` | Product page has rendered | `product_id`, `category` | Discovery PM |
| `added_to_cart` | Server confirms the basket update | `product_id`, `quantity` | Discovery PM |
| `checkout_started` | Checkout screen has rendered | `cart_value`, `item_count` | Checkout PM |
| `payment_submitted` | Payment request is sent to the provider | `payment_method`, `cart_value` | Checkout PM |
| `payment_failed` | Provider returns an error | `payment_method`, `error_code` | Checkout PM |
| `order_completed` | Server confirms the order | `order_id`, `order_value`, `payment_method` | Checkout PM |

## Metric definitions

These are written down once so every dashboard uses the same meaning.

| Metric | Definition |
|---|---|
| **Session conversion** | Sessions with an `order_completed` ÷ sessions with an `app_opened` |
| **Step conversion** | Sessions reaching step N ÷ sessions reaching step N−1 |
| **Payment success rate** | `order_completed` ÷ `payment_submitted`, counted per session |
| **Signup cohort** | All users whose `user_signed_up` falls in the same ISO week (Monday start) |
| **Order retention, week N** | Share of a cohort that placed at least one order in week N after signup (week 0 = days 0 to 6) |
| **Early orders** | Number of orders a user places in their first 14 days |
| **Activated user** | A user with 2 or more early orders (the threshold is chosen from the data, see `sql/06_activation.sql`) |

## Change process

1. A PM proposes a new event or property as a row in the CSV, in a pull request.
2. Analytics reviews the name, trigger and properties against the rules above.
3. Engineering ships it behind the app version listed in `added_in_version`.
4. The data-quality checks run on the next day of data. An event that is not in the plan shows up there.

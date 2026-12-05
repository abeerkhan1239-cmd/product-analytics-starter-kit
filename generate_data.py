"""Generate synthetic event data for the fictional Korbly grocery app.

The events follow tracking-plan/tracking_plan.csv. A few things are planted on purpose so the
analysis has something real to find (they are listed in the README under "What was planted"):

  * Android 4.2.0 (released 15 Sep 2026) breaks PayPal payments; 4.2.1 (3 Nov) fixes it.
  * iOS 4.2.0 sends "Order Completed" instead of "order_completed" (a tracking-plan violation).
  * Retries create duplicate events with the same event_id.
  * Some events have no user_id, and some web orders have no order_value.

Users differ in a hidden "fit" score that drives how often they come back. On top of that, every
completed order builds a habit (more sessions afterwards), and new users get a first-order voucher
for 14 days. So early orders partly cause retention and partly just reveal fit; the PM note says
an experiment is needed to tell the two apart.

Run:  python3 generate_data.py          -> data/events.csv
"""
from __future__ import annotations

import csv
import math
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

SEED = 42
N_USERS = 9000
SIGNUP_START = datetime(2026, 6, 1)
SIGNUP_END = datetime(2026, 10, 31)
DATA_END = datetime(2026, 11, 30, 23, 59)
RELEASE_42 = datetime(2026, 9, 15)
RELEASE_421 = datetime(2026, 11, 3)

CHANNELS = ["paid_social", "search", "referral", "organic"]
CHANNEL_P = [0.35, 0.25, 0.15, 0.25]
# Beta(a, b) for the hidden fit score per channel: referral users fit best, paid social worst.
CHANNEL_FIT = {"paid_social": (1.6, 4.0), "search": (2.2, 3.4), "referral": (3.0, 2.6), "organic": (2.4, 3.0)}
PLATFORMS = ["ios", "android", "web"]
PLATFORM_P = [0.45, 0.43, 0.12]
CATEGORIES = ["fruit_veg", "dairy", "bakery", "drinks", "snacks", "household", "meat_fish"]
PAY_METHODS = {
    "ios": (["card", "paypal", "apple_pay"], [0.35, 0.25, 0.40]),
    "android": (["card", "paypal", "google_pay"], [0.35, 0.40, 0.25]),
    "web": (["card", "paypal"], [0.55, 0.45]),
}

OUT = Path(__file__).parent / "data" / "events.csv"
FIELDS = [
    "event_id", "event_name", "timestamp", "user_id", "session_id", "platform", "app_version",
    "signup_channel", "product_id", "category", "quantity", "cart_value", "item_count",
    "payment_method", "error_code", "order_id", "order_value",
]

rng = np.random.default_rng(SEED)


def app_version(platform: str, ts: datetime, lag42: float, lag421: float) -> str:
    if platform == "web":
        return "web"
    if ts >= RELEASE_421 + timedelta(days=lag421):
        return "4.2.1"
    if ts >= RELEASE_42 + timedelta(days=lag42):
        return "4.2.0"
    return "4.1.0"


def simulate_session(rows, base, user_id, session_id, platform, ts, ver, fit, voucher) -> bool:
    """Append one session's events to rows. Returns True if it ended in an order."""
    common = {**base, "user_id": user_id, "session_id": session_id, "platform": platform, "app_version": ver}
    clock = ts

    def emit(name: str, **props) -> None:
        nonlocal clock
        clock += timedelta(seconds=int(rng.integers(5, 90)))
        rows.append({**common, "event_id": uuid.UUID(int=int(rng.integers(0, 2**63))).hex,
                     "event_name": name, "timestamp": clock.isoformat(timespec="seconds"), **props})

    emit("app_opened")
    if rng.random() > 0.80:
        return False
    for _ in range(1 + rng.poisson(2.5)):
        emit("product_viewed", product_id=f"p{int(rng.integers(1, 800)):04d}", category=rng.choice(CATEGORIES))
    if rng.random() > 0.18 + 0.45 * fit + (0.15 if voucher else 0):
        return False
    items = 1 + rng.poisson(5)
    for _ in range(min(items, 4)):  # log a few add events, not every item
        emit("added_to_cart", product_id=f"p{int(rng.integers(1, 800)):04d}", quantity=int(1 + rng.poisson(0.6)))
    cart_value = round(float(rng.gamma(4.0, 9.5)) + 8, 2)
    if rng.random() > 0.72:
        return False
    emit("checkout_started", cart_value=cart_value, item_count=items)
    if rng.random() > 0.86:
        return False
    methods, mp = PAY_METHODS[platform]
    method = rng.choice(methods, p=mp)
    emit("payment_submitted", payment_method=method, cart_value=cart_value)

    success_p, error = 0.94, "CARD_DECLINED"
    if platform == "android" and ver == "4.2.0" and method == "paypal":
        success_p, error = 0.32, "PAYPAL_REDIRECT_TIMEOUT"
    if rng.random() > success_p:
        emit("payment_failed", payment_method=method, error_code=error)
        return False

    name = "Order Completed" if (platform == "ios" and ver == "4.2.0") else "order_completed"
    value = "" if (platform == "web" and rng.random() < 0.02) else cart_value
    emit(name, order_id=f"o{uuid.UUID(int=int(rng.integers(0, 2**63))).hex[-12:]}",
         order_value=value, payment_method=method)
    return True


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    rows: list[dict] = []
    span_days = (SIGNUP_END - SIGNUP_START).days

    for u in range(N_USERS):
        user_id = f"u{u:05d}"
        channel = rng.choice(CHANNELS, p=CHANNEL_P)
        platform = rng.choice(PLATFORMS, p=PLATFORM_P)
        fit = rng.beta(*CHANNEL_FIT[channel])
        # Signups grow a little over time (later days are more likely).
        day = int(span_days * rng.beta(1.3, 1.0))
        signup_at = SIGNUP_START + timedelta(days=day, hours=float(rng.uniform(7, 22)))
        lag42, lag421 = rng.exponential(5), rng.exponential(4)

        base = dict.fromkeys(FIELDS, "")
        rows.append({**base, "event_id": uuid.UUID(int=int(rng.integers(0, 2**63))).hex,
                     "event_name": "user_signed_up", "timestamp": signup_at.isoformat(timespec="seconds"),
                     "user_id": user_id, "platform": platform,
                     "app_version": app_version(platform, signup_at, lag42, lag421),
                     "signup_channel": channel})

        # Sessions happen day by day. Each completed order builds a habit (more sessions later),
        # and the first 14 days have a first-order voucher (more likely to buy).
        half_life = 8 + 90 * fit
        orders_so_far = 0
        s_idx = 0
        d = 0
        while True:
            day_ts = signup_at + timedelta(days=d)
            if day_ts > DATA_END:
                break
            habit = (1.0, 1.4, 2.6)[min(orders_so_far, 2)]
            p = (0.02 + 0.22 * fit) * habit * math.exp(-d / (half_life * habit))
            if d == 0 or rng.random() < min(p, 0.9):
                ts = signup_at + timedelta(minutes=2) if d == 0 else day_ts.replace(
                    hour=int(rng.integers(7, 23)), minute=int(rng.integers(0, 60)), second=0)
                if ts <= DATA_END:
                    voucher = d < 14 and orders_so_far == 0
                    if simulate_session(rows, base, user_id, f"{user_id}-s{s_idx:03d}", platform, ts,
                                        app_version(platform, ts, lag42, lag421), fit, voucher):
                        orders_so_far += 1
                    s_idx += 1
            d += 1

    # Data-quality noise: retries (exact duplicates) and lost user_ids.
    dupes = [dict(r) for r in rows if rng.random() < 0.015]
    for r in rows:
        if r["event_name"] in ("app_opened", "product_viewed") and rng.random() < 0.004:
            r["user_id"] = ""
    rows.extend(dupes)
    rows.sort(key=lambda r: r["timestamp"])

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows):,} events for {N_USERS:,} users -> {OUT}")


if __name__ == "__main__":
    main()

"""Checks that the SQL does what the README says. Run after run_sql.py:  python3 -m pytest -q"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
RES = ROOT / "results"


@pytest.fixture(scope="module")
def con():
    db = ROOT / "data" / "korbly.db"
    if not db.exists():
        pytest.skip("run generate_data.py and run_sql.py first")
    c = sqlite3.connect(db)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_clean_events_have_no_duplicate_ids(con):
    assert one(con, "SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM events") == 0


def test_clean_events_only_use_tracking_plan_names(con):
    assert one(con, "SELECT COUNT(*) FROM events WHERE event_name NOT IN (SELECT event_name FROM tracking_plan)") == 0


def test_clean_events_all_have_a_user(con):
    assert one(con, "SELECT COUNT(*) FROM events WHERE user_id IS NULL OR user_id = ''") == 0


def test_cleaning_keeps_every_real_order(con):
    """Renamed iOS orders must be recovered, not dropped: clean orders = distinct raw order_ids."""
    raw = one(con, "SELECT COUNT(DISTINCT order_id) FROM raw_events WHERE order_id <> '' AND user_id <> ''")
    assert one(con, "SELECT COUNT(*) FROM orders") == raw


def test_one_signup_per_user(con):
    assert one(con, "SELECT COUNT(*) FROM users") == one(
        con, "SELECT COUNT(DISTINCT user_id) FROM events WHERE event_name = 'user_signed_up'")


def test_funnel_only_goes_down():
    f = pd.read_csv(RES / "funnel.csv")
    assert f.sessions.is_monotonic_decreasing


def test_incident_found_on_the_right_release_only():
    df = pd.read_csv(RES / "payment_success_by_version_method.csv")
    broken = (df.platform == "android") & (df.app_version == "4.2.0") & (df.payment_method == "paypal")
    assert df[broken].success_pct.iloc[0] < 50
    assert df[broken].top_error.iloc[0] == "PAYPAL_REDIRECT_TIMEOUT"
    assert (df[~broken].success_pct > 85).all()


def test_cohort_table_has_no_unfinished_weeks():
    df = pd.read_csv(RES / "cohort_retention.csv", parse_dates=["cohort_week"])
    week_end = df.cohort_week + pd.to_timedelta(7 * (df.week_n + 1) + 6, unit="D")
    assert (week_end <= pd.Timestamp("2026-11-30")).all()


def test_retention_rises_with_early_orders():
    df = pd.read_csv(RES / "activation_buckets.csv", dtype={"early_orders": str}).sort_values("early_orders")
    assert df.retained_w5_8_pct.is_monotonic_increasing

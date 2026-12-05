"""Draw the charts in charts/ from the CSVs that run_sql.py wrote to results/.

Run:  python3 make_charts.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).parent
RES, OUT = ROOT / "results", ROOT / "charts"

INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
SERIES = ["#257de0", "#f47230", "#00b894"]  # fixed order: blue, orange, aqua
PLATFORM_COLOR = {"ios": SERIES[0], "android": SERIES[1], "web": SERIES[2]}
PLATFORM_LABEL = {"ios": "iOS", "android": "Android", "web": "Web"}
INCIDENT = (pd.Timestamp("2026-09-15"), pd.Timestamp("2026-11-03"))

plt.rcParams.update({
    "font.family": "Helvetica Neue", "font.size": 11, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlesize": 14,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 26,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.axisbelow": True, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def subtitle(ax, text: str) -> None:
    ax.text(0, 1.02, text, transform=ax.transAxes, color=INK2, fontsize=10.5, va="bottom")


def source(fig, script: str) -> None:
    fig.text(0.01, -0.07, f"Source: {script} · synthetic data for a fictional app", color=INK2, fontsize=8.5)


def save(fig, name: str) -> None:
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote charts/" + name)


def funnel() -> None:
    df = pd.read_csv(RES / "funnel.csv")
    labels = {"app_opened": "Opened app", "product_viewed": "Viewed a product", "added_to_cart": "Added to cart",
              "checkout_started": "Started checkout", "payment_submitted": "Tapped Pay", "order_completed": "Order placed"}
    fig, ax = plt.subplots(figsize=(9, 4.6))
    y = np.arange(len(df))[::-1]
    ax.barh(y, df.pct_of_sessions, color=SERIES[0], height=0.62)
    for yi, (_, r) in zip(y, df.iterrows()):
        step = "" if pd.isna(r.pct_of_previous_step) else f"   ({r.pct_of_previous_step:.0f}% of previous step)"
        ax.text(r.pct_of_sessions + 1, yi, f"{r.pct_of_sessions:.0f}%{step}", va="center", fontsize=10, color=INK)
    ax.set_yticks(y, [labels[s] for s in df.step])
    ax.set_xlim(0, 118)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_title("1 in 5 sessions ends in an order")
    subtitle(ax, f"Share of {int(df.sessions.iloc[0]):,} sessions that reach each step, Jun to Nov 2026. "
                 "The biggest drop is before the cart.")
    source(fig, "sql/03_funnel.sql")
    save(fig, "01_funnel.png")


def payment_weekly() -> None:
    df = pd.read_csv(RES / "payment_success_weekly.csv", parse_dates=["week"])
    df = df[df.week < "2026-11-30"]  # last week is incomplete
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.axvspan(*INCIDENT, color="#f9f9f9", zorder=0)
    ax.text(INCIDENT[0] + pd.Timedelta(days=2), 52, "Android 4.2.0 live\n(15 Sep to 3 Nov)", color=INK2, fontsize=9.5)
    for p in ["ios", "android", "web"]:
        d = df[df.platform == p]
        ax.plot(d.week, d.success_pct, color=PLATFORM_COLOR[p], lw=2, marker="o", ms=4,
                markeredgecolor=SURFACE, markeredgewidth=1, label=PLATFORM_LABEL[p])
    ax.set_ylim(50, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower left", frameon=False, ncol=3)
    ax.set_title("Android payments broke after release 4.2.0")
    subtitle(ax, "Payment success rate by week: orders ÷ taps on Pay. Weeks with fewer than 30 payments are hidden.")
    source(fig, "sql/04_payment_incident.sql")
    save(fig, "02_payment_success_weekly.png")


def ios_raw_vs_clean() -> None:
    df = pd.read_csv(RES / "ios_orders_if_not_cleaned.csv", parse_dates=["week"])
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.plot(df.week, df.orders_all_names, color=SERIES[0], lw=2, marker="o", ms=4, label="After cleaning (real orders)")
    ax.plot(df.week, df.orders_raw_name_only, color=SERIES[1], lw=2, marker="o", ms=4, ls="--",
            label='Raw data, counting only "order_completed"')
    ax.set_ylim(0, None)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="center", bbox_to_anchor=(0.4, 0.33), frameon=False)
    ax.set_title("A naming bug made iOS orders look like they vanished")
    subtitle(ax, 'iOS 4.2.0 sent "Order Completed" instead of "order_completed". Weekly iOS orders, raw vs cleaned.')
    source(fig, "sql/01_data_quality.sql")
    save(fig, "03_ios_tracking_bug.png")


def cohort_heatmap() -> None:
    df = pd.read_csv(RES / "cohort_retention.csv")
    grid = df.pivot(index="cohort_week", columns="week_n", values="retention_pct")
    sizes = df.groupby("cohort_week").cohort_size.first()
    cmap = LinearSegmentedColormap.from_list("blues", ["#eef5fe", "#84b9f3", "#257de0", "#0e3d7e"])
    cmap.set_bad(SURFACE)
    fig, ax = plt.subplots(figsize=(10, 7.2))
    data = grid.values
    ax.imshow(np.ma.masked_invalid(data), cmap=cmap, vmin=0, vmax=60, aspect="auto")
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=8,
                        color="#ffffff" if v > 30 else INK)
    ax.set_xticks(range(data.shape[1]), [f"W{c}" for c in grid.columns])
    ax.set_yticks(range(data.shape[0]),
                  [f"{pd.Timestamp(w):%d %b}  (n={sizes[w]})" for w in grid.index], fontsize=9)
    ax.grid(False)
    ax.tick_params(length=0)
    ax.set_xlabel("Weeks since signup")
    ax.set_title("About 1 in 3 new users orders in week 0, then about 1 in 8 per week")
    subtitle(ax, "% of each signup-week cohort that placed an order in week N. Blank = week not over yet.")
    source(fig, "sql/05_cohort_retention.sql")
    save(fig, "04_cohort_retention.png")


def activation() -> None:
    df = pd.read_csv(RES / "activation_buckets.csv", dtype={"early_orders": str})
    fig, ax = plt.subplots(figsize=(8, 4.6))
    colors = ["#b6d5f8" if o in ("0", "1") else SERIES[0] for o in df.early_orders]
    bars = ax.bar(df.early_orders, df.retained_w5_8_pct, color=colors, width=0.6)
    for b, (_, r) in zip(bars, df.iterrows()):
        ax.text(b.get_x() + b.get_width() / 2, r.retained_w5_8_pct + 1.5, f"{r.retained_w5_8_pct:.0f}%",
                ha="center", fontsize=11, fontweight="bold")
    ax.axhline(50, color=INK2, lw=1, ls=":")
    ax.text(3.45, 51.5, "half still ordering", color=INK2, fontsize=9, ha="right")
    ax.set_ylim(0, 90)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xticks(range(len(df)), [f"{o} order{'' if o == '1' else 's'}\n{u:,} users ({p:.0f}%)"
                                   for o, u, p in zip(df.early_orders, df.users, df.pct_of_users)])
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Orders in the first 14 days")
    ax.set_title("Two orders in the first 14 days is the activation line")
    subtitle(ax, "% of users still ordering in weeks 5 to 8, by number of early orders (users with 9+ weeks of data).")
    source(fig, "sql/06_activation.sql")
    save(fig, "05_activation.png")


def channels() -> None:
    df = pd.read_csv(RES / "retention_by_channel.csv")
    names = {"paid_social": "Paid social", "search": "Search ads", "referral": "Referral", "organic": "Organic"}
    df = df.sort_values("week8_pct")
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.barh([names[c] for c in df.signup_channel], df.week8_pct, color=SERIES[0], height=0.55)
    for i, (_, r) in enumerate(df.iterrows()):
        ax.text(r.week8_pct + 0.4, i, f"{r.week8_pct:.0f}%   ({r.users:,} users)", va="center", fontsize=10)
    ax.set_xlim(0, 30)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_title("Paid social users are the least likely to stay")
    subtitle(ax, "% of users who placed an order in week 8 after signup, by signup channel.")
    source(fig, "sql/05_cohort_retention.sql")
    save(fig, "06_retention_by_channel.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    funnel()
    payment_weekly()
    ios_raw_vs_clean()
    cohort_heatmap()
    activation()
    channels()

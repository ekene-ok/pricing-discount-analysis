"""Draw the README charts from the results files."""
from pathlib import Path
import pandas as pd
import brand_style as bs

ROOT = Path(__file__).resolve().parents[1]
RES, OUT = ROOT / "results", ROOT / "charts"
C = bs.PROJECT["pricing-discount-analysis"]
SRC = "Tidewell synthetic deal data, 3,000 new deals, July 2024 to June 2025"


def main():
    OUT.mkdir(exist_ok=True)

    # 1. Quarter-end price realization
    q = pd.read_csv(RES / "quarter_end_discounts.csv").set_index("timing")
    rows = ["Last 2 weeks of quarter", "Rest of quarter"]
    v = [q.loc[r, "price_realization"] * 100 for r in rows]
    fig, ax = bs.chart(height=3.4, label_in=2.0)
    bs.titles(fig, f"Deals closed in a quarter's last two weeks keep {v[0]:.0f}% of list price, against {v[1]:.0f}%",
              "Price realization: net ARR as a share of list ARR")
    bs.hbar(ax, ["Last 2 weeks", "Rest of quarter"], v, {0}, lambda x: f"{x:.0f}%", C, xmax=100,
            sublabels=[f"{q.loc[r, 'deals']:,} deals" for r in rows])
    bs.credit(fig, SRC)
    bs.save(fig, OUT / "01_quarter_end_realization.png")

    # 2. Rep discounting
    r = pd.read_csv(RES / "rep_comparison.csv")
    fig, ax = bs.chart(height=3.4, label_in=2.2)
    bs.titles(fig, f"A fifth of reps discount {r.avg_discount_pct[0] - r.avg_discount_pct[1]:.0f} points more, "
                   "with no better renewal",
              "Average discount; deals are the same size in both groups")
    bs.hbar(ax, ["Top fifth of reps", "Other reps"], list(r.avg_discount_pct), {0}, lambda x: f"{x:.0f}%", C, xmax=30,
            sublabels=[f"{n} reps, {ren:.0%} renew" for n, ren in zip(r.reps, r.renewal_rate)])
    bs.credit(fig, SRC)
    bs.save(fig, OUT / "02_rep_discounting.png")

    # 3. Add-ons and renewal
    a = pd.read_csv(RES / "renewal_by_addons.csv")
    fig, ax = bs.chart(height=4.2, label_in=0.0, xaxis="ticks")
    bs.titles(fig, f"Accounts with two or more add-ons renew at {a.renewal_rate.iloc[2]:.0%}, "
                   f"against {a.renewal_rate.iloc[0]:.0%} for core only",
              "Renewal at 12 months by package bought")
    bs.vbar(ax, list(a.package), list(a.renewal_rate * 100), {2}, lambda x: f"{x:.0f}%", C, ymax=100)
    bs.credit(fig, SRC)
    bs.save(fig, OUT / "03_renewal_by_addons.png")

    # 4. Levers
    lv = pd.read_csv(RES / "levers.csv")
    s = pd.read_csv(RES / "summary.csv").set_index("metric")["value"]
    fig, ax = bs.chart(height=3.8, label_in=2.6)
    bs.titles(fig, f"Three fixes are worth \\${s['total_low_thousands'] / 1e3:.1f}M to "
                   f"\\${s['total_high_thousands'] / 1e3:.1f}M a year in ARR",
              "Low and high case for each lever, based on the assumptions in run_analysis.py")
    labels = ["Discount approvals", "Better bundle", "Quarter-end review"]
    order = [1, 2, 0]
    lo = [lv.low_arr[i] / 1e6 for i in order]
    hi = [lv.high_arr[i] / 1e6 for i in order]
    mid = [(a_ + b_) / 2 for a_, b_ in zip(lo, hi)]
    bs.dotrange(ax, labels, mid, lo, hi, {0, 1, 2}, lambda x: "", C, xlim=(0, 3.6), zero=False,
                sublabels=["top fifth of reps", "for core-only accounts", "last 2 weeks of quarter"])
    for y, a_, b_ in zip(range(len(labels))[::-1], lo, hi):
        ax.text(a_ - 0.05, y, f"${a_:.1f}M", ha="right", va="center", fontsize=bs.VALUE, color=bs.INK)
        ax.text(b_ + 0.05, y, f"${b_:.1f}M", ha="left", va="center", fontsize=bs.VALUE, color=bs.INK)
    bs.credit(fig, SRC)
    bs.note(ax, mid[0], 2.42, "dot: middle of the low and high case", ha="center", va="bottom")
    bs.save(fig, OUT / "04_levers.png")
    print("charts saved")


if __name__ == "__main__":
    main()

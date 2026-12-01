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

    # 4. Levers: first-order sizing against net of second-order effects
    s = pd.read_csv(RES / "summary.csv").set_index("metric")["value"]
    s = s.apply(lambda v: float(v) if str(v).replace(".", "", 1).replace("-", "", 1).isdigit() else v)
    lv = pd.read_csv(RES / "levers_net.csv").set_index("lever")
    order = ["Discount approvals for the top fifth of reps", "Better bundle for core-only accounts",
             "Quarter-end deal desk review"]
    labels = ["Discount approvals", "Better bundle", "Quarter-end review"]
    first = [lv.loc[o, "first_order"] / 1e6 for o in order]
    net = [lv.loc[o, "net_competitive_exempt"] / 1e6 for o in order]
    fig, ax = bs.chart(height=4.0, label_in=1.9)
    bs.titles(fig, f"Two fixes net \\${s['recommended_thousands'] / 1e3:.1f}M; the quarter-end review loses money",
              "ARR a year at the likely assumptions: first-order sizing against net value")
    bs.paired_hbar(ax, labels, first, net, {0, 1, 2}, lambda x: f"{'-' if x < 0 else ''}\\${abs(x):.1f}M", C,
                   names=("First-order", "Net"))
    ax.set_xlim(min(net) * 2.6, max(first) * 1.42)
    for t in ax.texts:                       # put a negative value's label outside its bar, on the left
        if t.get_text().startswith("-"):
            x, y = t.get_position()
            t.set_position((min(net) - max(first) * 0.015, y))
            t.set_ha("right")
    bs.credit(fig, SRC + "; won and lost deals")
    bs.save(fig, OUT / "04_levers.png")

    # 5. Win rate by discount, with and without a competitor
    w = pd.read_csv(RES / "win_rate_by_discount.csv")
    bands = ["0 to 10%", "11 to 20%", "21 to 30%", "Over 30%"]
    fig, ax = bs.chart(height=4.2, label_in=0.5, xaxis="ticks", right_in=1.7)
    bs.titles(fig, f"A discount point wins deals only when a competitor is in the room",
              f"Win rate by discount band; 10 more points add {s['win_per_10_competitive']:.0f} points of win rate "
              f"with a competitor, {s['win_per_10_other']:.0f} without")
    for kind, col, lw in [("No competitor", bs.CONTEXT, 2), ("Competitor in the deal", C, 2.4)]:
        y = [w[(w.deal_type == kind) & (w.discount_band == b_)].win_rate.iloc[0] * 100 for b_ in bands]
        ax.plot(range(4), y, color=col, linewidth=lw, marker="o", markersize=6)
        ax.text(3.15, y[-1], kind, color=bs.INK if col == C else bs.MUTED, fontsize=bs.VALUE, va="center")
    ax.set_xticks(range(4))
    ax.set_xticklabels(bands)
    ax.set_yticks([50, 60, 70, 80, 90])
    bs.line_axes(ax, yfmt=lambda v: f"{v:.0f}%")
    ax.set_ylim(45, 92)
    bs.credit(fig, SRC + "; won and lost deals")
    bs.save(fig, OUT / "05_win_rate.png")

    # 6. What decides the net value
    sens = pd.read_csv(RES / "sensitivity.csv").iloc[::-1]
    base = s["net_base_thousands"] * 1e3
    fig, ax = bs.chart(height=4.4, label_in=3.0, right_in=0.9)
    bs.titles(fig, "How much a discount point wins deals decides the value more than any lever",
              "Net ARR a year as each assumption moves from low to high, others at their likely value")
    for y, (_, r) in enumerate(sens.iterrows()):
        lo, hi = sorted([r.at_low, r.at_high])
        top = y == len(sens) - 1
        ax.barh(y, (hi - lo) / 1e6, left=lo / 1e6, height=0.55, color=C if top else bs.CONTEXT, linewidth=0)
        ax.text(lo / 1e6 - 0.03, y, f"\\${lo / 1e6:.1f}M", ha="right", va="center", fontsize=bs.VALUE,
                color=bs.INK if top else bs.MUTED)
        ax.text(hi / 1e6 + 0.03, y, f"\\${hi / 1e6:.1f}M", ha="left", va="center", fontsize=bs.VALUE,
                color=bs.INK if top else bs.MUTED)
    ax.set_yticks(range(len(sens)))
    ax.set_yticklabels(sens.assumption)
    for i, tl in enumerate(ax.get_yticklabels()):
        tl.set_color(bs.INK if i == len(sens) - 1 else bs.MUTED)
    ax.axvline(base / 1e6, color=bs.INK, linewidth=1)
    ax.set_xlim(sens.at_low.min() / 1e6 - 0.5, sens.at_high.max() / 1e6 + 0.5)
    ax.set_xticks([])
    bs.credit(fig, SRC + "; competitive deals exempt from approvals")
    bs.save(fig, OUT / "06_what_decides_it.png")
    print("charts saved")


if __name__ == "__main__":
    main()

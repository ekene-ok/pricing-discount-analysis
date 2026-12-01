"""Generate synthetic closed-won deals for Tidewell, a fictional care operations platform for long-term care facilities.

Tidewell prices per licensed bed per month: a core platform plus four optional add-ons. Reps can discount.
The data covers 3,000 new deals closed from July 2024 to June 2025, each with its first renewal outcome
twelve months later.

Planted effects the analysis has to find from the data alone:
  1. Deals closed in the last two weeks of a quarter carry about 6 points more discount
  2. A fifth of reps (8 of 40) discount about 8 points more on comparable deals
  3. Discount depth has no effect on renewal
  4. Accounts with two or more add-ons renew more often than core-only accounts
  5. The newest add-on (AI documentation) has the lowest attach rate
  6. Deals lost along the way (data/lost_deals.csv): win rate rises with discount, steeply when a competitor
     is in the deal (35% of deals) and barely otherwise. Planted win probability:
     logit = 0.6 + slope x (discount - 15), slope 0.06 a point in competitive deals and 0.015 otherwise.
     Lost deals are drawn alongside each won deal so that won and lost together follow that curve.

A hidden file (data/_truth.csv) marks the heavy-discounting reps. Only the tests read it.
The lost deals use a separate random stream, so adding them left the won deals exactly as before.
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261126
WIN_BASE, SLOPE_COMPETITIVE, SLOPE_OTHER, COMPETITIVE_SHARE = 0.6, 0.06, 0.015, 0.35
N = 3_000
OUT = Path(__file__).resolve().parents[1] / "data"
CORE = 40.0
ADDONS = {"analytics": 8.0, "billing": 10.0, "telehealth": 6.0, "ai_documentation": 12.0}
ATTACH = {"analytics": 0.32, "billing": 0.28, "telehealth": 0.18, "ai_documentation": 0.12}


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def main():
    rng = np.random.default_rng(SEED)
    OUT.mkdir(exist_ok=True)

    reps = [f"R{i:02d}" for i in range(1, 41)]
    heavy = set(rng.choice(reps, 8, replace=False))
    pd.DataFrame({"rep_id": reps, "heavy_discounter": [r in heavy for r in reps]}).to_csv(OUT / "_truth.csv", index=False)

    # Close dates cluster at quarter end: 25% of deals land in the last 14 days of a quarter
    start = np.datetime64("2024-07-01")
    days = np.arange(365)
    dates = start + days.astype("timedelta64[D]")
    q_end = np.array([pd.Timestamp(d).is_quarter_end or (pd.Timestamp(d) + pd.offsets.QuarterEnd(0) - pd.Timestamp(d)).days < 14
                      for d in dates])
    w = np.where(q_end, 0.25 / q_end.sum(), 0.75 / (~q_end).sum())
    close = rng.choice(dates, N, p=w)
    quarter_end = q_end[(close - start).astype(int)]

    segment = rng.choice(["Small", "Mid", "Large"], N, p=[0.50, 0.35, 0.15])
    beds = np.select([segment == "Small", segment == "Mid"],
                     [rng.integers(30, 60, N), rng.integers(60, 150, N)], rng.integers(150, 401, N))
    rep = rng.choice(reps, N)
    is_heavy = np.isin(rep, list(heavy))

    lift = np.select([segment == "Small", segment == "Mid"], [0.0, 0.3], 0.6)
    attach = {a: rng.random(N) < sigmoid(np.log(p / (1 - p)) + lift) for a, p in ATTACH.items()}
    per_bed = CORE + sum(attach[a] * price for a, price in ADDONS.items())
    list_arr = beds * per_bed * 12

    base = np.select([segment == "Small", segment == "Mid"], [14.0, 12.0], 18.0)
    discount = np.clip(base + 8.0 * is_heavy + 6.0 * quarter_end + rng.normal(0, 5, N), 0, 50).round(1)
    net_arr = (list_arr * (1 - discount / 100)).round(2)

    n_addons = sum(attach[a].astype(int) for a in ADDONS)
    renew_logit = 2.0 + 0.25 * (n_addons == 1) + 0.6 * (n_addons >= 2) - 0.3 * (segment == "Small") + 0.0 * discount
    renewed = rng.random(N) < sigmoid(renew_logit)

    deals = pd.DataFrame({
        "deal_id": [f"D-{i:05d}" for i in range(1, N + 1)], "close_date": close, "rep_id": rep,
        "segment": segment, "beds": beds, "term_years": rng.choice([1, 3], N, p=[0.65, 0.35]),
        "list_arr": list_arr.round(2), "discount_pct": discount, "net_arr": net_arr,
    })
    lines = [pd.DataFrame({"deal_id": deals.deal_id, "product": "core", "list_per_bed_month": CORE})]
    for a, price in ADDONS.items():
        lines.append(pd.DataFrame({"deal_id": deals.deal_id[attach[a]], "product": a, "list_per_bed_month": price}))
    lines = pd.concat(lines).sort_values(["deal_id", "product"])
    renewals = pd.DataFrame({"deal_id": deals.deal_id, "renewed_at_12_months": renewed})

    # Lost deals: a separate random stream so the won deals above are unchanged
    rng2 = np.random.default_rng(SEED + 1)
    deals["competitive"] = rng2.random(N) < COMPETITIVE_SHARE
    slope = np.where(deals.competitive, SLOPE_COMPETITIVE, SLOPE_OTHER)
    p_win = sigmoid(WIN_BASE + slope * (deals.discount_pct - 15))
    n_lost = rng2.poisson((1 - p_win) / p_win)
    idx = np.repeat(np.arange(N), n_lost)
    lost = deals.iloc[idx][["close_date", "rep_id", "segment", "beds", "list_arr", "discount_pct", "competitive"]].copy()
    lost.insert(0, "deal_id", [f"L-{i:05d}" for i in range(1, len(lost) + 1)])
    lost.to_csv(OUT / "lost_deals.csv", index=False)

    deals.to_csv(OUT / "deals.csv", index=False)
    lines.to_csv(OUT / "deal_lines.csv", index=False)
    renewals.to_csv(OUT / "renewals.csv", index=False)
    print(f"Wrote {N} won deals, {len(lost)} lost deals and {len(lines)} deal lines to {OUT}")


if __name__ == "__main__":
    main()

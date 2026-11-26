"""Find where price leaks, test whether discounts buy retention, and size three fixes.

1. Quarter-end discounting: extra discount on deals closed in the last two weeks of a quarter,
   holding segment and rep constant (regression coefficient)
2. Rep discounting: each rep's average discount after removing segment and timing; the top fifth
   are compared with the rest on deal size and renewal
3. Discount and renewal: logistic regression of renewal on discount, segment and add-ons, reported as
   the change in renewal per 10 points of discount, with a 500-sample bootstrap interval
4. Packaging: a "Better" bundle (analytics and billing) offered to core-only accounts

Value uses stated assumptions (SHARE constants below) and reports a low and high case.
"""
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
BOOT = 500
SEED = 5
QUARTER_END_RECOVERY = (0.25, 0.50)   # assumption: share of quarter-end excess discount a deal desk recovers
REP_RECOVERY = (0.50, 1.00)           # assumption: share of heavy reps' excess discount recovered with approvals
BUNDLE_TAKE_UP = (0.15, 0.25)         # assumption: share of core-only accounts that take the Better bundle
BUNDLE_PRICE_OFF = 0.10               # Better bundle priced 10% below buying both add-ons separately
BUNDLE_PER_BED_MONTH = 8.0 + 10.0     # analytics + billing list price


def run_sql(con):
    for f in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(f.read_text())


def ols(y, X):
    X = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta, y - X @ beta


def main():
    RES.mkdir(exist_ok=True)
    os.chdir(ROOT)
    con = duckdb.connect()
    run_sql(con)
    for t in ["price_waterfall", "quarter_end_discounts", "rep_discounts", "renewal_by_discount",
              "addon_attach", "renewal_by_addons"]:
        con.execute(f"SELECT * FROM {t}").df().to_csv(RES / f"{t}.csv", index=False)

    df = con.execute("SELECT * FROM deal_view ORDER BY deal_id").df()
    df["quarter_end"] = df.quarter_end.astype(bool)
    df["renewed"] = df.renewed_at_12_months.astype(int)
    seg = pd.get_dummies(df.segment, drop_first=True).astype(float)
    reps = pd.get_dummies(df.rep_id, drop_first=True).astype(float)

    # 1. Quarter-end effect, holding segment and rep constant
    beta, _ = ols(df.discount_pct.values, np.column_stack([df.quarter_end.astype(float), seg, reps]))
    qe_points = beta[1]
    qe_list = df.loc[df.quarter_end, "list_arr"].sum()
    qe_excess = qe_list * qe_points / 100

    # 2. Rep effect, holding segment and timing constant
    _, resid = ols(df.discount_pct.values, np.column_stack([df.quarter_end.astype(float), seg]))
    df["excess_discount"] = resid
    rep = df.groupby("rep_id").agg(deals=("deal_id", "size"), excess_points=("excess_discount", "mean"),
                                    avg_net_arr=("net_arr", "mean"), renewal_rate=("renewed", "mean"))
    rep = rep.sort_values("excess_points", ascending=False)
    top = rep.head(len(rep) // 5).index
    rep["group"] = np.where(rep.index.isin(top), "Top fifth of discounters", "Other reps")
    rep.round(3).to_csv(RES / "rep_excess_discount.csv")
    is_top = df.rep_id.isin(top)
    gap_points = df.loc[is_top, "excess_discount"].mean() - df.loc[~is_top, "excess_discount"].mean()
    top_excess = (df.loc[is_top, "list_arr"] * gap_points / 100).sum()
    rep_compare = pd.DataFrame({
        "group": ["Top fifth of discounters", "Other reps"],
        "reps": [len(top), len(rep) - len(top)],
        "deals": [int(is_top.sum()), int((~is_top).sum())],
        "avg_discount_pct": [round(df.loc[is_top, "discount_pct"].mean(), 1), round(df.loc[~is_top, "discount_pct"].mean(), 1)],
        "avg_list_arr": [round(df.loc[is_top, "list_arr"].mean()), round(df.loc[~is_top, "list_arr"].mean())],
        "renewal_rate": [round(df.loc[is_top, "renewed"].mean(), 3), round(df.loc[~is_top, "renewed"].mean(), 3)],
    })
    rep_compare.to_csv(RES / "rep_comparison.csv", index=False)

    # 3. Does discount buy renewal?
    X = pd.concat([df[["discount_pct"]], seg, pd.get_dummies(df.n_addons.clip(upper=2).astype(str),
                                                             prefix="addons", drop_first=True).astype(float)], axis=1)

    def renewal_per_10(Xm, y):
        m = LogisticRegression(C=1e6, max_iter=2000).fit(Xm, y)
        up = Xm.copy()
        up["discount_pct"] = up["discount_pct"] + 10
        return (m.predict_proba(up)[:, 1] - m.predict_proba(Xm)[:, 1]).mean()

    est = renewal_per_10(X, df.renewed)
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(BOOT):
        i = rng.integers(0, len(df), len(df))
        boots.append(renewal_per_10(X.iloc[i].reset_index(drop=True), df.renewed.iloc[i].reset_index(drop=True)))
    lo, hi = np.quantile(boots, [0.025, 0.975])

    # 4. Packaging: Better bundle for core-only accounts
    core = df[df.n_addons == 0]
    bundle_arr_per_account = (core.beds * BUNDLE_PER_BED_MONTH * 12 * (1 - BUNDLE_PRICE_OFF)
                              * (1 - core.discount_pct / 100)).mean()
    bundle = [len(core) * s * bundle_arr_per_account for s in BUNDLE_TAKE_UP]

    ren = pd.read_csv(RES / "renewal_by_addons.csv").set_index("package")
    att = pd.read_csv(RES / "addon_attach.csv").set_index("add_on")
    wf = pd.read_csv(RES / "price_waterfall.csv").set_index("segment")
    qe = pd.read_csv(RES / "quarter_end_discounts.csv").set_index("timing")

    levers = pd.DataFrame([
        ("Quarter-end deal desk review", qe_excess * QUARTER_END_RECOVERY[0], qe_excess * QUARTER_END_RECOVERY[1]),
        ("Discount approvals for the top fifth of reps", top_excess * REP_RECOVERY[0], top_excess * REP_RECOVERY[1]),
        ("Better bundle for core-only accounts", bundle[0], bundle[1]),
    ], columns=["lever", "low_arr", "high_arr"])
    levers[["low_arr", "high_arr"]] = levers[["low_arr", "high_arr"]].round(-3)
    levers.to_csv(RES / "levers.csv", index=False)

    summary = pd.DataFrame([
        ("deals", len(df)),
        ("list_arr_millions", wf.loc["All deals", "list_arr_millions"]),
        ("discount_millions", wf.loc["All deals", "discount_millions"]),
        ("price_realization", wf.loc["All deals", "price_realization"]),
        ("quarter_end_discount_pct", qe.loc["Last 2 weeks of quarter", "avg_discount_pct"]),
        ("rest_discount_pct", qe.loc["Rest of quarter", "avg_discount_pct"]),
        ("quarter_end_extra_points", round(qe_points, 1)),
        ("quarter_end_share_of_deals", round(df.quarter_end.mean(), 3)),
        ("top_reps_extra_points", round(gap_points, 1)),
        ("top_reps_renewal", rep_compare.renewal_rate[0]),
        ("other_reps_renewal", rep_compare.renewal_rate[1]),
        ("renewal_change_per_10_points", round(est * 100, 1)),
        ("renewal_ci_low", round(lo * 100, 1)),
        ("renewal_ci_high", round(hi * 100, 1)),
        ("core_only_renewal", ren.loc["Core only", "renewal_rate"]),
        ("two_plus_renewal", ren.loc["2 or more", "renewal_rate"]),
        ("core_only_share", round(len(core) / len(df), 3)),
        ("ai_attach", att.loc["AI documentation", "attach_rate"]),
        ("analytics_attach", att.loc["Analytics", "attach_rate"]),
        ("total_low_thousands", round(levers.low_arr.sum() / 1e3)),
        ("total_high_thousands", round(levers.high_arr.sum() / 1e3)),
    ], columns=["metric", "value"])
    summary.to_csv(RES / "summary.csv", index=False)
    print(summary.to_string(index=False))
    print(levers.to_string(index=False))
    print(rep_compare.to_string(index=False))


if __name__ == "__main__":
    main()

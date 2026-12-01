"""Find where price leaks, test whether discounts buy retention, and size three fixes.

1. Quarter-end discounting: extra discount on deals closed in the last two weeks of a quarter,
   holding segment and rep constant (regression coefficient)
2. Rep discounting: each rep's average discount after removing segment and timing; the top fifth
   are compared with the rest on deal size and renewal
3. Discount and renewal: logistic regression of renewal on discount, segment and add-ons, reported as
   the change in renewal per 10 points of discount, with a 500-sample bootstrap interval
4. Packaging: a "Better" bundle (analytics and billing) offered to core-only accounts
5. Second-order effects, which turn the first-order levers into net value:
   - Win rate: won and lost deals together show how much a discount point buys in win rate, with and
     without a competitor. Cutting discount loses some deals; that loss is netted off each lever
   - Timing: a quarter-end review pushes some deals into the next quarter; most still close, a few die
   - Cannibalization: some bundle buyers would have bought both add-ons at full price anyway
   10,000 draws over the assumption ranges give the net range, a one-at-a-time swing shows what decides it,
   and a power check sizes a rep-level test of the approval policy

Value uses stated assumptions (constants below) and reports a low and high case.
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
# Second-order assumptions: (low, likely, high)
SLIP_SHARE = (0.20, 0.30, 0.40)       # share of reviewed quarter-end deals that slip to the next quarter
SLIP_DEATH = (0.05, 0.10, 0.15)       # share of slipped deals that never close
CANNIBAL = (0.15, 0.25, 0.35)         # share of bundle buyers who would have bought both add-ons at full price
DRAWS = 10_000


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

    # 5. Second-order effects
    so = second_order(con, df, is_top, gap_points, qe_points, core, bundle_arr_per_account)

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
        *so.items(),
    ], columns=["metric", "value"])
    summary.to_csv(RES / "summary.csv", index=False)
    print(summary.to_string(index=False))
    print(levers.to_string(index=False))
    print(rep_compare.to_string(index=False))


def win_model(opp, rng=None):
    """Logistic win model: discount, competitor, discount x competitor, segment. Optional bootstrap resample."""
    if rng is not None:
        opp = opp.iloc[rng.integers(0, len(opp), len(opp))].reset_index(drop=True)
    X = win_features(opp)
    return LogisticRegression(C=1e6, max_iter=3000).fit(X, opp.won.astype(int))


def win_features(d):
    comp = d.competitive.astype(float).to_numpy()
    disc = d.discount_pct.to_numpy() - 15
    return pd.DataFrame({"disc": disc, "comp": comp, "disc_comp": disc * comp,
                         "mid": (d.segment == "Mid").astype(float).to_numpy(),
                         "small": (d.segment == "Small").astype(float).to_numpy()})


def keep_ratio(model, deals, cut):
    """Expected share of these won deals still won if their discount is cut by `cut` points."""
    before = model.predict_proba(win_features(deals))[:, 1]
    after = model.predict_proba(win_features(deals.assign(discount_pct=deals.discount_pct - cut)))[:, 1]
    return after / before


def lever_values(model, df, is_top, gap_points, qe_points, core, bundle_arr, p, cap_competitive=True):
    """Net ARR of each lever after win-rate, timing and cannibalization effects. p: assumption values."""
    # Approvals for the top fifth: cut their excess by the recovery share; deals lost to the higher price come off
    top = df[is_top]
    if not cap_competitive:
        top = top[~top.competitive]
    cut = gap_points * p["rep_recovery"]
    k = keep_ratio(model, top, cut)
    new_net = top.list_arr * (1 - (top.discount_pct - cut) / 100) * k
    approvals = (new_net - top.net_arr).sum()
    # Quarter-end review (deals over 15% only, per the policy): recovered points, less deals lost to price,
    # less slipped deals that die
    qe = df[df.quarter_end & (df.discount_pct > 15)]
    cut_q = qe_points * p["qe_recovery"]
    kq = keep_ratio(model, qe, cut_q)
    new_q = qe.list_arr * (1 - (qe.discount_pct - cut_q) / 100) * kq * (1 - p["slip"] * p["slip_death"])
    quarter_end = (new_q - qe.net_arr).sum()
    # Bundle: take-up as before, less buyers who would have paid full price for both add-ons anyway
    takers = len(core) * p["take_up"]
    full_addons = bundle_arr / (1 - BUNDLE_PRICE_OFF)
    bundle_net = takers * (1 - p["cannibal"]) * bundle_arr - takers * p["cannibal"] * (full_addons - bundle_arr)
    return {"approvals": approvals, "quarter_end": quarter_end, "bundle": bundle_net}


def second_order(con, df, is_top, gap_points, qe_points, core, bundle_arr):
    opp = con.execute("SELECT * FROM opportunities").df()
    opp["competitive"] = opp.competitive.astype(bool)
    con.execute("SELECT * FROM win_rate_by_discount").df().to_csv(RES / "win_rate_by_discount.csv", index=False)
    df = df.assign(competitive=df.competitive.astype(bool))
    model = win_model(opp)

    # Win-rate change for 10 more discount points, by deal type, with a bootstrap interval
    def per10(m, comp):
        base = opp[opp.competitive == comp]
        up = base.assign(discount_pct=base.discount_pct + 10)
        return (m.predict_proba(win_features(up))[:, 1] - m.predict_proba(win_features(base))[:, 1]).mean()
    rng = np.random.default_rng(SEED + 2)
    boot_models = [win_model(opp, rng) for _ in range(200)]
    eff = {c: (per10(model, c), *np.quantile([per10(m, c) for m in boot_models], [0.025, 0.975]))
           for c in (True, False)}

    names = ["rep_recovery", "qe_recovery", "slip", "slip_death", "take_up", "cannibal", "elasticity"]
    lo_hi = {"rep_recovery": (REP_RECOVERY[0], 0.75, REP_RECOVERY[1]),
             "qe_recovery": (QUARTER_END_RECOVERY[0], 0.375, QUARTER_END_RECOVERY[1]),
             "slip": SLIP_SHARE, "slip_death": SLIP_DEATH,
             "take_up": (BUNDLE_TAKE_UP[0], 0.20, BUNDLE_TAKE_UP[1]), "cannibal": CANNIBAL}
    likely = {k: v[1] for k, v in lo_hi.items()}

    # First-order (as originally sized, at the likely values) against net
    first = {"approvals": (df.loc[is_top, "list_arr"] * gap_points / 100).sum() * likely["rep_recovery"],
             "quarter_end": (df.loc[df.quarter_end & (df.discount_pct > 15), "list_arr"].sum() * qe_points / 100)
             * likely["qe_recovery"],
             "bundle": len(core) * likely["take_up"] * bundle_arr}
    net = lever_values(model, df, is_top, gap_points, qe_points, core, bundle_arr, likely)
    net_exempt = lever_values(model, df, is_top, gap_points, qe_points, core, bundle_arr, likely, cap_competitive=False)

    # 10,000 draws: assumptions from triangular ranges, the win model from the bootstrap set
    drng = np.random.default_rng(SEED + 3)
    totals, firsts = [], []
    for i in range(DRAWS // 50):           # 200 bootstrap models x 50 assumption draws each
        m = boot_models[i]
        for _ in range(50):
            p = {k: drng.triangular(*v) for k, v in lo_hi.items()}
            v = lever_values(m, df, is_top, gap_points, qe_points, core, bundle_arr, p, cap_competitive=False)
            totals.append(sum(v.values()))
            firsts.append(v["approvals"] + v["bundle"])        # recommended plan: no quarter-end review
    totals, firsts = np.array(totals), np.array(firsts)

    # One at a time swing on the net total (competitive deals exempt from the cap)
    def total(p, m=model):
        return sum(lever_values(m, df, is_top, gap_points, qe_points, core, bundle_arr, p, cap_competitive=False).values())
    base = total(likely)
    # Elasticity swing: move only the discount slopes to their bootstrap 2.5% and 97.5% values
    import copy
    slopes = np.array([[m.coef_[0][0], m.coef_[0][2]] for m in boot_models])
    def with_slopes(q_):
        m = copy.deepcopy(model)
        m.coef_[0][0], m.coef_[0][2] = np.quantile(slopes[:, 0], q_), np.quantile(slopes[:, 1], q_)
        return m
    flat, steep = with_slopes(0.025), with_slopes(0.975)
    labels = {"rep_recovery": "Share of heavy reps' excess recovered", "qe_recovery": "Share of quarter-end excess recovered",
              "slip": "Quarter-end deals that slip", "slip_death": "Slipped deals that never close",
              "take_up": "Bundle take-up", "cannibal": "Bundle buyers who'd pay full price anyway"}
    rows = [{"assumption": labels[k], "at_low": total({**likely, k: v[0]}), "at_high": total({**likely, k: v[2]})}
            for k, v in lo_hi.items()]
    rows.append({"assumption": "How much a discount point wins deals", "at_low": total(likely, flat), "at_high": total(likely, steep)})
    sens = pd.DataFrame(rows)
    sens["swing"] = (sens.at_high - sens.at_low).abs()
    sens.sort_values("swing", ascending=False).to_csv(RES / "sensitivity.csv", index=False)

    lv = pd.DataFrame({"lever": ["Discount approvals for the top fifth of reps", "Quarter-end deal desk review",
                                 "Better bundle for core-only accounts"],
                       "first_order": [first["approvals"], first["quarter_end"], first["bundle"]],
                       "net_cap_all": [net["approvals"], net["quarter_end"], net["bundle"]],
                       "net_competitive_exempt": [net_exempt["approvals"], net_exempt["quarter_end"], net_exempt["bundle"]]})
    lv.round(-3).to_csv(RES / "levers_net.csv", index=False)

    # Test design: randomize reps, measure win rate. Rep-to-rep spread in win rate from the data
    rep_win = opp.groupby("rep_id").won.mean()
    opp_per_rep_quarter = len(opp) / opp.rep_id.nunique() / 4
    sd_rep = float(np.sqrt(max(rep_win.var(ddof=1) - rep_win.mean() * (1 - rep_win.mean()) / (len(opp) / opp.rep_id.nunique()), 1e-6)))
    prng = np.random.default_rng(SEED + 4)
    power = []
    for quarters in (1, 2, 3):
        n = int(round(opp_per_rep_quarter * quarters))
        for drop in (0.03, 0.05):
            hits = 0
            for _ in range(2000):
                a = np.clip(prng.normal(rep_win.mean(), sd_rep, 20), 0.01, 0.99)
                b = np.clip(prng.normal(rep_win.mean() - drop, sd_rep, 20), 0.01, 0.99)
                ra, rb = prng.binomial(n, a) / n, prng.binomial(n, b) / n
                se = np.sqrt(ra.var(ddof=1) / 20 + rb.var(ddof=1) / 20)
                hits += (ra.mean() - rb.mean()) / se > 1.96
            power.append({"quarters": quarters, "win_rate_drop_points": round(drop * 100), "power": hits / 2000})
    power = pd.DataFrame(power)
    power.to_csv(RES / "test_power.csv", index=False)

    q = lambda x: round(float(x), 3)
    return {
        "opportunities": len(opp), "lost_deals": int((~opp.won).sum()), "win_rate": q(opp.won.mean()),
        "competitive_share": q(opp.competitive.mean()),
        "win_per_10_competitive": round(eff[True][0] * 100, 1), "win_per_10_competitive_low": round(eff[True][1] * 100, 1),
        "win_per_10_competitive_high": round(eff[True][2] * 100, 1),
        "win_per_10_other": round(eff[False][0] * 100, 1), "win_per_10_other_low": round(eff[False][1] * 100, 1),
        "win_per_10_other_high": round(eff[False][2] * 100, 1),
        "first_order_likely_thousands": round(sum(first.values()) / 1e3),
        "net_cap_all_thousands": round(sum(net.values()) / 1e3),
        "net_exempt_thousands": round(sum(net_exempt.values()) / 1e3),
        "approvals_first_thousands": round(first["approvals"] / 1e3),
        "approvals_cap_all_thousands": round(net["approvals"] / 1e3),
        "approvals_exempt_thousands": round(net_exempt["approvals"] / 1e3),
        "net_p10_thousands": round(np.percentile(totals, 10) / 1e3),
        "net_p90_thousands": round(np.percentile(totals, 90) / 1e3),
        "net_base_thousands": round(base / 1e3),
        "top_swing": sens.sort_values("swing", ascending=False).assumption.iloc[0],
        "recommended_thousands": round((net_exempt["approvals"] + net_exempt["bundle"]) / 1e3),
        "recommended_p10_thousands": round(np.percentile(firsts, 10) / 1e3),
        "recommended_p90_thousands": round(np.percentile(firsts, 90) / 1e3),
        "qe_negative_share": q(np.mean(totals - firsts < 0)),
        "qe_first_thousands": round(first["quarter_end"] / 1e3),
        "qe_net_thousands": round(net["quarter_end"] / 1e3),
        "bundle_first_thousands": round(first["bundle"] / 1e3),
        "bundle_net_thousands": round(net["bundle"] / 1e3),
        "rep_win_sd_points": round(sd_rep * 100, 1),
        "opp_per_rep_quarter": round(opp_per_rep_quarter),
        "power_3pt_1q": q(power.query("quarters == 1 and win_rate_drop_points == 3").power.iloc[0]),
        "power_3pt_2q": q(power.query("quarters == 2 and win_rate_drop_points == 3").power.iloc[0]),
        "power_5pt_1q": q(power.query("quarters == 1 and win_rate_drop_points == 5").power.iloc[0]),
        "power_5pt_2q": q(power.query("quarters == 2 and win_rate_drop_points == 5").power.iloc[0]),
    }


if __name__ == "__main__":
    main()

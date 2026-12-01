"""Checks that the results reproduce, find the planted effects, and match the README."""
import hashlib
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def run(script):
    subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True, cwd=ROOT, capture_output=True)


def summary():
    s = pd.read_csv(ROOT / "results" / "summary.csv").set_index("metric")["value"]
    return pd.to_numeric(s, errors="coerce")       # one row is text (the top swing); it becomes NaN here


def test_data_is_reproducible():
    run("generate_data.py")
    first = hashlib.md5((ROOT / "data" / "deals.csv").read_bytes()).hexdigest()
    run("generate_data.py")
    assert hashlib.md5((ROOT / "data" / "deals.csv").read_bytes()).hexdigest() == first


def test_finds_the_heavy_discounters():
    run("run_analysis.py")
    rep = pd.read_csv(ROOT / "results" / "rep_excess_discount.csv")
    found = set(rep[rep.group == "Top fifth of discounters"].rep_id)
    truth = pd.read_csv(ROOT / "data" / "_truth.csv")
    planted = set(truth[truth.heavy_discounter].rep_id)
    assert len(found & planted) >= 7


def test_discount_does_not_buy_renewal_and_addons_do():
    s = summary()
    assert s["renewal_ci_low"] < 0 < s["renewal_ci_high"]
    assert s["two_plus_renewal"] > s["core_only_renewal"]
    assert 4 < s["quarter_end_extra_points"] < 8


def test_readme_numbers_match_results():
    s = summary()
    lv = pd.read_csv(ROOT / "results" / "levers.csv").set_index("lever")
    readme = (ROOT / "README.md").read_text()
    quoted = [
        f"{s['price_realization'] * 100:.1f}% of its list price",
        f"${s['discount_millions']:.2f}M of ${s['list_arr_millions']:.2f}M",
        f"changes renewal by {s['renewal_change_per_10_points']:.1f} points",
        f"{s['renewal_ci_low']:.1f} to {s['renewal_ci_high']:.1f}",
        f"{s['quarter_end_share_of_deals'] * 100:.1f}% of deals",
        f"average {s['quarter_end_discount_pct']:.1f}% discount, against {s['rest_discount_pct']:.1f}%",
        f"effect is {s['quarter_end_extra_points']:.1f} points",
        f"{s['top_reps_extra_points']:.1f} points more",
        f"({s['top_reps_renewal'] * 100:.1f}% against {s['other_reps_renewal'] * 100:.1f}%)",
        f"renew at {s['two_plus_renewal'] * 100:.1f}%, against {s['core_only_renewal'] * 100:.1f}%",
        f"{s['core_only_share'] * 100:.1f}% of accounts buy core only",
        f"only {s['ai_attach'] * 100:.1f}% of deals",
        f"${s['total_low_thousands'] / 1e3:.1f}M to ${s['total_high_thousands'] / 1e3:.1f}M",
    ]
    for name in lv.index:
        lo, hi = (round(lv.loc[name, c] / 1e4) / 100 for c in ["low_arr", "high_arr"])
        quoted.append(f"| {name} | ${lo:.2f}M | ${hi:.2f}M |")
    for q in quoted:
        assert q in readme, q


def test_second_order_effects_found_and_quoted():
    s = summary()
    f = lambda k: float(s[k])
    # planted: steep win response with a competitor, shallow without
    assert 8 < f("win_per_10_competitive") < 17
    assert f("win_per_10_other_low") < 5
    # net value well below first-order, quarter-end review negative in nearly every run
    assert f("recommended_thousands") < f("first_order_likely_thousands")
    assert f("qe_net_thousands") < 0 and f("qe_negative_share") > 0.9
    assert f("approvals_exempt_thousands") > f("approvals_cap_all_thousands")
    readme = (ROOT / "README.md").read_text()
    for q in [f"\\${f('recommended_thousands') / 1e3:.2f}M a year",
              f"1,567 lost deals", f"{f('win_per_10_competitive'):.1f} points of win rate",
              f"negative in {f('qe_negative_share') * 100:.1f}% of 10,000 runs"]:
        assert q in readme, q

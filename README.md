# Pricing and Discount Analysis: Where Is Our Price Leaking, and How Should We Package to Fix It?

An analysis of 3,000 new deals at Tidewell, a fictional care operations platform for long-term care facilities, priced per licensed bed with four optional add-ons. It follows price from list to net, finds where discounting leaks revenue, tests whether discounts buy customers who stay, and sizes three fixes: a deal desk for quarter-end deals, discount approvals, and a bundle for core-only accounts.

Built in **DuckDB SQL**, with Python for the data generation, regression, bootstrap, scenarios and charts.

## The question

Tidewell books 81.8% of its list price: discounts gave away **$33.12M of $181.66M** in list ARR over a year of new deals. Sales says discounts are needed to win and keep customers. **Is that true, where is the discount going, and what would recover it?**

## The result

**Tighten discount approvals, add a deal desk review for quarter-end deals, and launch a Better bundle for core-only accounts.** Together they are worth $3.9M to $7.3M a year in ARR.

- **Discounts do not buy retention.** Holding segment and add-ons constant, 10 more points of discount changes renewal by -0.6 points (95% bootstrap interval -2.6 to 1.2). Every discount point beyond what wins the deal is lost revenue
- **Quarter-end pressure costs price.** The 25.1% of deals closed in a quarter's last two weeks average 21.4% discount, against 15.6% for the rest, and keep 77% of list price against 83%. Holding segment and rep constant, the quarter-end effect is 5.8 points
- **A fifth of reps drive the excess.** Eight of 40 reps discount 23.4% on average against 15.4%, 7.9 points more on comparable deals. Their deals are the same size ($60,162 against $60,656 list ARR) and renew no better (89.9% against 88.3%)
- **Packaging is the growth lever.** Accounts with two or more add-ons renew at 91.9%, against 84.6% for core only, and 28.6% of accounts buy core only. The newest add-on, AI documentation, attaches to only 14.8% of deals

## Charts

![Deals closed in a quarter's last two weeks keep 77% of list price, against 83%](charts/01_quarter_end_realization.png)

![A fifth of reps discount 8 points more, with no better renewal](charts/02_rep_discounting.png)

![Accounts with two or more add-ons renew at 92%, against 85% for core only](charts/03_renewal_by_addons.png)

![Three fixes are worth $3.9M to $7.3M a year in ARR](charts/04_levers.png)

## What it's worth

| Lever | Low | High | Assumption |
|---|---|---|---|
| Discount approvals for the top fifth of reps | $1.52M | $3.03M | Recover half to all of their excess discount |
| Better bundle for core-only accounts | $1.78M | $2.96M | 15% to 25% of core-only accounts take the bundle at 10% off |
| Quarter-end deal desk review | $0.65M | $1.30M | Recover a quarter to half of the quarter-end excess |
| **Total** | **$3.9M** | **$7.3M** | |

The levers overlap slightly (some heavy-discount deals close at quarter end), so treat the total as an upper bound for each case. The data covers closed-won deals only, so it cannot show deals lost to a higher price: the discount policy includes a win-rate guardrail for that reason.

## The fixes

- [docs/discount_policy.md](docs/discount_policy.md): approval tiers, the quarter-end rule, and how to tell if it works
- [docs/packaging.md](docs/packaging.md): good, better, best packages with prices and a rollout with a holdout group

## Method

1. **Data:** 3,000 new deals from July 2024 to June 2025, with beds, products, list and net ARR, rep, close date and 12-month renewal. The data is synthetic, generated with planted effects (see `scripts/generate_data.py`)
2. **Price waterfall and segments:** `sql/03_price_waterfall.sql`
3. **Quarter-end and rep discounting:** `sql/04` and `sql/05`, then regressions in `scripts/run_analysis.py` that hold segment, timing and rep constant
4. **Discount and renewal:** logistic regression of renewal on discount, segment and number of add-ons, reported as the change in renewal per 10 points of discount, with a 500-sample bootstrap interval
5. **Packaging:** add-on attach and renewal by package (`sql/07_addons.sql`), and the bundle scenario in `scripts/run_analysis.py`

## How to run

```
pip install -r requirements.txt
python scripts/generate_data.py
python scripts/run_analysis.py
python scripts/make_charts.py
pytest tests
```

## What is in the repo

| Path | Contents |
|---|---|
| `scripts/generate_data.py` | Synthetic deals, deal lines and renewals (fixed seed) |
| `sql/` | Load, deal view, price waterfall, quarter-end, rep discounts, renewal by discount, add-ons |
| `scripts/run_analysis.py` | Adjusted effects, bootstrap, lever scenarios |
| `scripts/make_charts.py` | The four charts |
| `results/` | Every table the README quotes |
| `docs/` | Discount approval policy and packaging proposal |
| `tests/` | Reproducibility and result checks |

All companies, deals and figures are fictional. The data is synthetic.

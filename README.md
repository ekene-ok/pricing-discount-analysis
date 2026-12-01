# Pricing and Discount Analysis: Where Is Our Price Leaking, and How Should We Package to Fix It?

**In one line:** discounts gave away 18% of list price without helping customers stay. Two fixes are worth about \$2.7M a year once lost deals are counted, half the first estimate, and a third fix would lose money.

Tidewell, a fictional software company for long-term care homes, keeps only 82% of its list price after discounts: \$33M given away in a year of new deals. Sales says discounts are needed to win and keep customers. I looked at 3,000 made-up deals won, plus 1,567 lost, to answer: **is that true, where is the discount going, and how do we get it back without losing deals?**

## What I found

- **Discounts don't keep customers.** Customers with bigger discounts renewed at about the same rate
- **Discounts do win deals, but only against a competitor.** With a rival in the deal, 10 more points of discount add about 12 points of win rate. Without one, they add about 2
- **So a blanket cap on discounts backfires.** Capping the heaviest discounters on every deal loses enough deals to cut its value by three quarters. Leaving competitive deals alone keeps much more
- **The quarter-end review loses money.** It wins back some price, but a few delayed deals never come back. That costs more than it saves in 99% of 10,000 runs
- **Bundles are the growth lever.** Customers with two or more add-ons renew at 92%, against 85% for the basic product. Some bundle buyers would have paid full price anyway, which trims its value by a quarter

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/04_levers_dark.png">
  <img alt="Two fixes net $2.7M; the quarter-end review loses money" src="charts/04_levers.png">
</picture>

**How to read it:** grey is each fix sized the simple way. Red is what's left after lost deals, delayed deals and bundle buyers who'd have paid more.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/05_win_rate_dark.png">
  <img alt="A discount point wins deals only when a competitor is in the room" src="charts/05_win_rate.png">
</picture>

**How to read it:** each line is the share of deals won at each discount level. The red line, deals with a competitor, climbs steeply. The grey line barely moves.

## What I'd do

1. Require approval for big discounts from the heaviest discounters, except when a competitor is in the deal
2. Skip the quarter-end review. Change the end-of-quarter pressure instead, for example by paying commission on yearly results
3. Launch a mid-tier bundle for customers who buy only the basic product
4. Test the approval rule for three quarters, not one. A shorter test can't tell whether win rate dropped

## Words used here

- **List price:** the published price before any discount
- **ARR (annual recurring revenue):** what customers pay per year
- **Win rate:** the share of sales deals that end in a signed contract
- **Add-on:** an optional extra product sold with the main one

<details>
<summary><b>The full analysis: method, detail and how to run it</b> (for technical readers)</summary>

## Tools and data

Built in **DuckDB SQL**, with Python for the data generation, regression, bootstrap, scenarios and charts.

## The question

Tidewell books 81.8% of its list price: discounts gave away **$33.12M of $181.66M** in list ARR over a year of new deals. Sales says discounts are needed to win and keep customers. **Is that true, where is the discount going, and what would recover it?**

## The result

**Tighten discount approvals for the heaviest discounters outside competitive deals, and launch a Better bundle for core-only accounts.** Sized the simple way, three fixes looked worth $3.9M to $7.3M a year in ARR. Net of lost deals, delayed deals and bundle cannibalization, the two that hold up are worth about $2.7M, and the quarter-end review loses money (see Second-order effects below).

- **Discounts do not buy retention.** Holding segment and add-ons constant, 10 more points of discount changes renewal by -0.6 points (95% bootstrap interval -2.6 to 1.2). Every discount point beyond what wins the deal is lost revenue
- **Quarter-end pressure costs price.** The 25.1% of deals closed in a quarter's last two weeks average 21.4% discount, against 15.6% for the rest, and keep 77% of list price against 83%. Holding segment and rep constant, the quarter-end effect is 5.8 points
- **A fifth of reps drive the excess.** Eight of 40 reps discount 23.4% on average against 15.4%, 7.9 points more on comparable deals. Their deals are the same size ($60,162 against $60,656 list ARR) and renew no better (89.9% against 88.3%)
- **Packaging is the growth lever.** Accounts with two or more add-ons renew at 91.9%, against 84.6% for core only, and 28.6% of accounts buy core only. The newest add-on, AI documentation, attaches to only 14.8% of deals

## Charts

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/02_rep_discounting_dark.png">
  <img alt="A fifth of reps discount 8 points more, with no better renewal" src="charts/02_rep_discounting.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/03_renewal_by_addons_dark.png">
  <img alt="Accounts with two or more add-ons renew at 92%, against 85% for core only" src="charts/03_renewal_by_addons.png">
</picture>

## What it's worth (first-order sizing)

| Lever | Low | High | Assumption |
|---|---|---|---|
| Discount approvals for the top fifth of reps | $1.52M | $3.03M | Recover half to all of their excess discount |
| Better bundle for core-only accounts | $1.78M | $2.96M | 15% to 25% of core-only accounts take the bundle at 10% off |
| Quarter-end deal desk review | $0.65M | $1.30M | Recover a quarter to half of the quarter-end excess |
| **Total** | **$3.9M** | **$7.3M** | |

The levers overlap slightly (some heavy-discount deals close at quarter end), so treat the total as an upper bound for each case. This first-order sizing ignores deals lost to a higher price; the next section adds them.

## Second-order effects: what the fixes are really worth

The sizing above counts only the price recovered. Three knock-on effects change it, and one of them reverses a recommendation.

**1. Lost deals.** The original data held only won deals, so it couldn't show deals lost to a higher price. Adding the 1,567 lost deals (4,567 opportunities, 65.7% won) shows how much a discount point buys in win rate. Ten more points add 12.5 points of win rate when a competitor is in the deal (95% bootstrap interval 10.1 to 15.0), and 1.9 points when none is (-1.2 to 4.6). 35.3% of deals have a competitor.

That changes the approval rule. Recovering three quarters of the heaviest discounters' excess on every deal is worth \$2.27M first-order, but only \$0.59M once lost deals come off. Leaving competitive deals out of the rule keeps \$0.97M.

**2. Delayed deals.** A quarter-end review holds deals over 15% for sign-off. Some slip into the next quarter (assumed 20% to 40%) and a few of those never close (5% to 15%). The review recovers \$0.86M in price but loses more in slipped and lost deals: net **-\$0.57M**, negative in 99.3% of 10,000 runs. The pressure comes from how sales is paid at quarter end, so that's where to fix it.

**3. Bundle buyers who'd have paid full price.** Some core-only accounts would have bought both add-ons at full price within the year (assumed 15% to 35%). For them, the bundle is a 10% discount, not new revenue. Net bundle value: \$1.71M against \$2.37M first-order.

| Lever (likely assumptions) | First-order | Net, cap on every deal | Net, competitive deals exempt |
|---|---|---|---|
| Discount approvals for the top fifth of reps | \$2.27M | \$0.59M | \$0.97M |
| Better bundle for core-only accounts | \$2.37M | \$1.71M | \$1.71M |
| Quarter-end deal desk review | \$0.86M | -\$0.57M | -\$0.57M |

**Recommended plan** (approvals with competitive deals exempt, plus the bundle, no quarter-end review): **\$2.68M a year**, 10th to 90th percentile \$2.27M to \$3.12M across 10,000 runs that vary the assumptions and the win model together.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/06_what_decides_it_dark.png">
  <img alt="How much a discount point wins deals decides the value more than any lever" src="charts/06_what_decides_it.png">
</picture>

Moving one assumption at a time (all three levers, competitive deals exempt), the biggest swing comes from how much a discount point wins deals: \$1.4M to \$3.0M across its bootstrap range. That is the number to measure next.

**Testing the approval rule.** Randomize the 40 reps into two groups of 20 and compare win rates. Each rep sees about 29 opportunities a quarter, and reps differ by about 2.6 points in win rate. With that spread:

| Test length | Chance of detecting a 3-point win-rate drop | A 5-point drop |
|---|---|---|
| 1 quarter | 18% | 41% |
| 2 quarters | 29% | 63% |
| 3 quarters | 38% | 78% |

So the policy's guardrail ("revisit if win rate falls more than 5 points") can't be read reliably in under three quarters, and a 3-point drop can't be read at all at this size. Read competitive deals on their own, where the effect is concentrated, and treat the first quarter as directional.

## The fixes

- [docs/discount_policy.md](docs/discount_policy.md): approval tiers, the quarter-end rule, and how to tell if it works
- [docs/packaging.md](docs/packaging.md): good, better, best packages with prices and a rollout with a holdout group

## Method

1. **Data:** 3,000 new deals won from July 2024 to June 2025, with beds, products, list and net ARR, rep, close date, competitor flag and 12-month renewal, plus 1,567 lost deals. The data is synthetic, generated with planted effects (see `scripts/generate_data.py`)
2. **Price waterfall and segments:** `sql/03_price_waterfall.sql`
3. **Quarter-end and rep discounting:** `sql/04` and `sql/05`, then regressions in `scripts/run_analysis.py` that hold segment, timing and rep constant
4. **Discount and renewal:** logistic regression of renewal on discount, segment and number of add-ons, reported as the change in renewal per 10 points of discount, with a 500-sample bootstrap interval
5. **Packaging:** add-on attach and renewal by package (`sql/07_addons.sql`), and the bundle scenario in `scripts/run_analysis.py`
6. **Second-order effects:** win rate by discount (`sql/08_win_rate.sql`), a logistic win model with a discount and competitor interaction, 200 bootstrap models, 10,000 draws, a one-at-a-time swing test and a power check for a rep-level test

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

</details>

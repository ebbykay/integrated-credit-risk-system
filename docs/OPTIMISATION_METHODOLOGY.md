# Optimisation methodology

Code: `credit_risk.portfolio`. Results: [monthly_portfolios_2015.json](../reports/monthly_portfolios_2015.json).

## Model

For loan *i* with principal *A*, monthly instalment *M* and charge-off probability *p*, choose *x* = 1 to fund it in full or 0 to decline:

maximise Σ x · [ (1 − p)(36M − A − cA) − p·g·A ]

subject to Σ x·A ≤ B and Σ x·p·g·A ≤ K

| Symbol | Meaning | Base value | Basis |
|---|---|---|---|
| B | Capital budget | 25% of the pool's principal | Assumption |
| K | Expected-loss limit | 10% of B | Assumption |
| g | Loss rate on charged-off principal | 60% | Assumption, to be measured |
| c | Cost over the term | 10% | Assumption |

This matches the general form of revenue less expected loss less cost. It is a two-constraint 0–1 knapsack, solved by HiGHS to a 0.01% gap.

## Checks

- Results match exhaustive search on small cases.
- Each solution is recomputed against both limits.
- It is compared with lowest-risk, highest-value and random orderings under the same limits.
- Nine settings vary one assumption at a time.

## Known weaknesses

1. **It selects the model's mistakes.** Choosing the highest estimates favours loans whose risk is understated. Selected loans charged off at 18.8% against 11.8% predicted.
2. **The loss limit relies on the same probabilities.** It never binds in the base policy and gave no protection.
3. **Cost is charged on repaid loans only**, and cash flows are not discounted. Both raise estimated value. Changing them needs approval.
4. **No concentration, liquidity or timing constraints.** Each month is optimised separately.

## Next methods, in order

| Method | Purpose | Condition |
|---|---|---|
| Corrected probabilities | Fix weakness 1 at its source | Interest rate experiment |
| Robust optimisation | Protect against understated risk by assuming a set number of probabilities are too low | If the correction is incomplete |
| Concentration limits | Cap exposure by purpose or state | Measured loss rates |
| Risk-return frontier | Show the trade-off instead of one answer | Measured loss rates |
| Stochastic programming | Optimise over simulated losses | A credible correlation for downturns |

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
| g | Loss rate on charged-off principal | 60% | Assumption. Measured at 36% before 2015, but using that rate made results worse |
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
3. **It assumes all 36 payments are made.** Selected loans that were repaid paid 95% of the contractual total. This removed USD 1.88 million of expected income.
4. **It showed no benefit over simple rankings on realised value.** In 2015 it returned USD −267,418, against −187,239 for lowest risk first and −169,081 for highest expected value first. These differences could be chance. [Backtest](../reports/backtest.json)
5. **Cost is charged on repaid loans only**, and cash flows are not discounted. Both raise estimated value. Changing them needs approval.
6. **No concentration, liquidity or timing constraints.** Each month is optimised separately.

## Next methods, in order

| Method | Purpose | Condition |
|---|---|---|
| Corrected probabilities | Fix weakness 1 at its source | The interest rate and a shift from recent portfolios [closed the 2015 gap](../reports/correction.json). They need a version that uses only outcomes known at the time |
| Expected cash flows with early repayment | Fix weakness 3 | Corrected probabilities first. Measured average rates alone [lowered realised value](../reports/measured_rates.json) |
| Robust optimisation | Protect against understated risk by assuming a set number of probabilities are too low | Lower priority after the correction |
| Concentration limits | Cap exposure by purpose or state | Corrected probabilities and loss assumption |
| Risk-return frontier | Show the trade-off instead of one answer | Corrected probabilities and loss assumption |
| Stochastic programming | Optimise over simulated losses | A credible correlation for downturns |

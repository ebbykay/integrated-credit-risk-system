# Project audit — 2026-12-29

Baseline: `main` at 4224168. This audit read the code, reports, documents, history and CI, and ran the test suite (35 passed on Python 3.12). The private source file and fitted model were unavailable, so no model was retrained and no portfolio was replayed.

## Status

| Area | Assessment |
|---|---|
| Stage | Stage 2 (quantitative risk engine) works, with the validity problem below. Stage 3 (decision support) exists as a local prototype. The plan assistant is an early, rule-based part of Stage 4. |
| Stack | Python package, scikit-learn, XGBoost, SciPy/HiGHS, offline HTML and JavaScript dashboard, FastAPI with SQLite. It suits the current scale. No migration is recommended. |
| Classification | Four classifiers, separate chronological partitions, locked choices, verified replay. Discrimination is modest (test ROC-AUC 0.659). |
| Portfolio | The optimiser matches exhaustive enumeration on small cases. Its inputs understate the risk of the loans it selects. |
| Forecasting | Disabled for want of outcome timing. The title still includes time series analysis. |
| Data | Audited and fingerprinted. Kept outside Git. Licence, official data dictionary and snapshot date remain unverified. |
| Security | Scrypt hashes, expiring sessions, request tokens, role checks, content security policy, loopback only. Suitable for synthetic cases. |

## Main finding

The base policy's selected loans charged off at 18.8%. The model predicted 11.8%. The equivalent gap across the whole 2015 cohort is 1.85 percentage points. The selected loans were also riskier than the average candidate (14.9%), although the model rated them safer. [Selection report](../reports/selection_risk_2015.json)

- The gap appears for all nine policies and all four classifiers. The 95% issue-month bootstrap interval for the base policy is 5.7 to 8.1 points.
- At the observed rate, the 60% loss assumption implies USD 4.36 million of losses. The expected-loss limit was USD 3.87 million and the model estimated USD 2.75 million.
- Estimated net value falls from USD 2.16 million to about USD 0.16 million. The break-even charge-off rate is about 19.4%.
- The loss limit never binds under the base policy. Capital alone determines that selection.

Predicted rates here weight loans by principal and observed rates weight them equally. Net value and break-even figures treat loans within a pool as alike. The loan-level backtest removes both approximations.

Two explanations fit this pattern. Choosing the highest estimates favours loans whose risk is underestimated. The model also excludes the interest rate, while the objective rewards high instalments, so the optimiser may favour loans that the lender priced as risky. The gap is widest under the 20% cost policy, which funds only the highest-yielding loans (28.5% against 11.9%). The backtest's price bands test the second explanation.

## Other findings

| # | Finding | Status |
|---|---|---|
| 1 | METHODOLOGY requires a simple baseline. None was reported. A constant 12.7% probability scores a Brier of 0.12716. XGBoost improves on it by 4.0%. | Reported in Chapter Four |
| 2 | At its F1 threshold XGBoost is 62.4% accurate. Labelling every loan as repaid gives 85.1%. Accuracy is a poor guide here and was not reported. | Reported in Chapter Four |
| 3 | Log loss, KS and Gini were missing. | Gini reported. `credit_risk.evaluation` computes the rest from the private data |
| 4 | The 60% loss rate has no empirical support in the repository. The source has payment and recovery fields that can measure it. | `credit_risk.backtest` measures it |
| 5 | Net value assumes 36 full payments. Early repayment reduces interest received. | `credit_risk.backtest` measures it |
| 6 | The objective charges the term cost on repaid loans only and does not discount cash flows. Both raise estimated value. | Open: needs approval |
| 7 | Training outcomes were not all known at the 2015 decision dates. The test shows performance across cohorts, which differs from a live backtest. | Documented already |
| 8 | Only 147 of 589,635 in-scope loans lack a final status, so exclusion of unresolved loans has little effect. | Recorded here |
| 9 | Oversized record identifiers crashed five workspace requests. | Fixed with a test |
| 10 | No fairness assessment exists. The source lacks protected attributes, which limits what can be tested. | Open |
| 11 | The public repository has no licence, and `main` is unprotected. | Owner's decision |
| 12 | `data/README.md` and `reports/README.md` said no audit or results existed. | Corrected |
| 13 | The verified package versions appeared only in prose. | Added `requirements-replay.txt` |

## Prioritised backlog

1. **Run the loan-level checks** on the private source and model, using the [README commands](../README.md#check-the-selected-loans-against-recorded-outcomes). Everything in items 2 and 3 depends on them.
2. **Decide how to correct selection risk.** Options: add the contractual rate to the model used for allocation, adjust probabilities using earlier selected portfolios, or tighten the limit. The first is approved as a separate experiment and implemented in `credit_risk.rate_experiment`, with its [protocol](DECISIONS.md) fixed in advance. Adoption would change the approved feature policy and needs separate approval. In a synthetic test, a single multiplier reduced the gap but did not remove it.
3. **Replace the 60% loss and full-repayment assumptions** with rates measured on 2012–2014 loans, then rerun the 2015 comparison as a labelled follow-up. The 2015 results have now been examined and can no longer serve as an untouched test.
4. **Settle the time series component with the supervisor.** The source includes last payment dates, which may allow approximate default timing and survival analysis. Check this before changing the title or scope.
5. **Verify provenance:** licence, official dictionary and snapshot date.
6. **Reconcile the proposal and thesis chapters** with the implemented methods and references.
7. **Case list** with one row per linked case, search and status filters (carried over from the previous handoff). Implemented. See the [guide](../app/WORKSPACE.md#find-a-case).
8. **Practitioner review and Ghanaian data.** Both need outside participants. Regulatory claims need verified sources first.

Language-model assistants and agents should wait until items 1–3 are resolved. They would present the same understated risk more persuasively.

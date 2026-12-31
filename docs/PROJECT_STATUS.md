# Project status — 2026-12-31

What works, what is only partly shown, and what is missing. Evidence links follow each claim. Work order is in the [roadmap](DEVELOPMENT_ROADMAP.md).

**Validated** means run on the real LendingClub file with results committed. **Tested** means the code passes tests on synthetic loans and has not yet run on the real file.

| Component | Status | Evidence or gap |
|---|---|---|
| Source audit | Validated | 2,260,701 rows, fingerprinted. [Audit](../reports/DATA_AUDIT.md) |
| Cohort and 16 features | Validated | 589,249 loans in four time-ordered partitions. [Dictionary](DATA_DICTIONARY.md) |
| Four classifiers | Validated | Test ROC-AUC 0.659 for XGBoost. [Validation](MODEL_VALIDATION.md) |
| Probability calibration | Validated, weak in 2015 | Predicts 13.0% against 14.9% observed |
| Extended metrics (log loss, KS) | Validated | [Results](../reports/extended_metrics.json) |
| Portfolio optimiser | Validated as an algorithm | Published portfolios reproduced exactly on 30 December. [Method](OPTIMISATION_METHODOLOGY.md) |
| Risk of the selected loans | **Defective** | 18.8% charged off against 11.8% predicted. Chance is a very unlikely explanation |
| Correction for selected loans | Validated as a follow-up, not adopted | Closed the 2015 gap, using outcomes not known at the time. [Results](../reports/correction.json) |
| Realised value of selected loans | Validated | USD −0.27 million against +2.16 million estimated. [Backtest](../reports/backtest.json) |
| Correction using the interest rate | Validated, partial | Halves the gap. Not adopted. [Experiment](../reports/rate_experiment.json) |
| Loss given default, exposure at default | Validated | Loss is 36% to 39% of principal, not the assumed 60%. [Outcomes](../reports/loan_outcomes.json) |
| Measured loss and repayment rates in the optimiser | Validated, **made results worse** | Not adopted. [Results](../reports/measured_rates.json) |
| Early repayment | **Modelled only as one average rate** | About 60% of repaid loans finish three or more months early |
| Expected loss, unexpected loss, stress tests | Computed from published totals | Still use the 60% assumption. [Report](../reports/credit_risk_engine.json) |
| Risk grades and score | Computed from published totals | Observed rates rise with every grade |
| Vintage analysis and default timing | Validated, approximate dates | [Vintages](../reports/vintage.json) |
| Time series forecasting | Validated, **unsuccessful** | Did not beat rates by loan age. [Results](../reports/forecast.json) |
| Survival analysis | Missing | Default timing now supports it |
| Local workspace and dashboard | Working prototype | Synthetic cases only. [Guide](../app/WORKSPACE.md) |
| Plan assistant and risk review | Working prototype | Rule-based, runs offline |
| Fairness assessment | Missing | The source has no protected attributes |
| Validation outside US loans | Missing | Needs local lender data |

## Research objectives

| Objective in the title | Position |
|---|---|
| Credit risk prediction | Met, with modest discrimination |
| Portfolio optimisation | Implemented. It showed no benefit over simple rankings on realised value |
| Integration of the two | Implemented. Testing it exposed the project's main finding |
| Time series analysis | Done, with a negative result: vintages and tested forecasts exist, but the forecasts failed. Confirm with the supervisor that this meets the title |

## Open

No real-data check is outstanding. The dataset's licence, official dictionary and snapshot date are unconfirmed. The correction needs a version that uses only outcomes known at the time, and a test on unused loans.

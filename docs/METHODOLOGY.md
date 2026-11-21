# Methodology and acceptance criteria

This is the development baseline. Reconcile it with the latest proposal and supervisor feedback before implementing empirical experiments.

## Data and prediction target

Use the complete available LendingClub accepted-loan file for the audit; any later sampling must be explicit and justified. Record provenance, permissions, file size, SHA-256 checksum, extraction or snapshot date if known, schema, counts, and date coverage.

A candidate binary target is Charged Off versus Fully Paid. Audit exact status values and decide how legacy variants are handled. Current, late, grace-period, and unresolved loans must not silently be labelled non-default. Charge-off is an operational label and must not be described as equivalent to every definition of default.

Accepted-loan data omit rejected applicants. Document selection bias. A terminal-status cohort can also favour loans that resolved sooner; assess maturity and censoring before claiming prospective performance.

## Feature availability and leakage

Specify the prediction point (application or origination) before choosing inputs. Maintain a feature whitelist with availability rationale. Exclude outcome, repayment, collection, recovery, and post-origination fields. Assess whether lender-assigned grades, interest rates, and funded amounts are available at the chosen prediction point.

Fit imputers, encoders, scalers, feature selection, and any resampling only on training partitions. Prevent identifiers or duplicate records from crossing partitions.

## Evaluation

Use chronological evaluation where feasible, with documented cohort maturity and limitations. Exact dates must follow the data audit. Keep training, validation/calibration, and final test roles separate. Do not tune against final test results.

Compare Logistic Regression, Decision Tree, Random Forest, and XGBoost on consistent partitions. Include a simple baseline and report class prevalence, ROC-AUC, PR-AUC, precision, recall, F1, confusion matrices, Brier score, and calibration. State the PR-AUC computation used. Select decision thresholds using validation data and explicit costs or capacity assumptions.

Select the final model using measured discrimination, calibration, interpretability, runtime, and business suitability. Do not declare a winner before experiments.

## Portfolio optimisation

Define the allocation decision before implementation: binary loan acceptance, continuous allocation, or a mixed-integer formulation. Do not assume partial funding is permitted.

For candidate i, let p_i be a calibrated charge-off probability, LGD_i an explicitly justified loss assumption, and x_i allocated exposure. An illustrative expected-loss budget is sum(p_i * LGD_i * x_i) <= L, alongside sum(x_i) <= B and candidate limits. Ensure probability horizon, loan term, exposure, and return calculations are compatible.

Specify the expected net-return objective with explicit cash-flow, funding-cost, and loss assumptions. A nominal annual interest rate is not automatically total realised loan profit. Estimated losses and returns must be labelled estimates.

Check solver status, non-negative allocations, budget, concentration, risk, and candidate constraints. Compare against transparent allocation baselines under identical assumptions. Report infeasible cases clearly and run sensitivity analyses for risk limits and loss assumptions.

## Conditional time series

Issue dates plus final loan statuses do not establish when defaults occurred or what was known at a historical forecast date. Do not construct historically claimed monthly default rates by assigning eventual charge-offs to origination months.

Forecasting requires credible event timing, historically observable outcomes, exposure denominators, sufficient coverage, and consistent definitions. Use only information available at each forecast origin. If suitable, compare with naive baselines using rolling-origin evaluation.

If these requirements fail, document the failed gate and restrict this component to clearly labelled descriptive analysis. Classification and optimisation can continue.

## Research and product outputs

Track configurations, data fingerprints, code commits, seeds, environment, and experiment metrics. Any illustrative or synthetic demonstration must be labelled. Reconcile all empirical citations with verified APA 7 references. The initial product is a research decision-support prototype requiring further validation before operational lending use.

## Implementation baseline adopted 2026-11-21

The detailed provisional design is now in [PROPOSAL_RECONCILIATION.md](PROPOSAL_RECONCILIATION.md). It supersedes the open formulation and date choices above: binary full-loan selection, 36-month loans from 2012–2015, with separate development, calibration, validation and test periods. The active audit checks the entire source file and reports candidate eligibility before feature validation. It does not fit any model or establish historical forecasting validity.

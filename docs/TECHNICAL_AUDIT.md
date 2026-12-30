# Technical audit — 2026-12-29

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

## Second pass, same day

Baseline: `main` at 3e9e322, after pull requests 2 to 4 were merged.

| Check | Result |
|---|---|
| Branches and pull requests | All four pull requests merged. No open issues. Older branches hold only merged work |
| Fitted model | Retrieved from private storage. Fingerprint matches the published model |
| Dependencies | `pip-audit` found no known vulnerabilities in the declared packages. The scan resolved XGBoost separately and did not cover it |
| CI | Runs all tests on Python 3.10 and 3.12. It has no browser, coverage or dependency checks |
| Source file | Still unavailable here. The Drive connector's 10 MB limit blocks the 390 MB file |
| Is the selection gap chance? | Very unlikely. See [risk methodology](RISK_METHODOLOGY.md#loss-distribution) |
| Full replay after the portfolio refactor | Added to the [notebook](../notebooks/run_private_checks.ipynb), run on 30 December. All published portfolios were reproduced |

The proposed technology stack was compared with the current one in [ARCHITECTURE.md](ARCHITECTURE.md#technology-choices). No replacement is justified yet.

The backlog has moved to the [roadmap](DEVELOPMENT_ROADMAP.md).

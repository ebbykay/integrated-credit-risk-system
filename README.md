# Integrated Credit Risk System

Development of an Integrated Credit Risk Prediction and Loan Portfolio Optimisation System Using Machine Learning and Time Series Analysis.

Research prototype by Ebenezer Kwakye. This repository is the working home for project development: code, methodology, decisions, reproducible experiments, documentation, and development progress.

## Current status

Start with [project status](docs/PROJECT_STATUS.md) and the [roadmap](docs/DEVELOPMENT_ROADMAP.md).

The research pipeline has audited the full LendingClub source, compared four classifiers on 589,249 eligible loans and evaluated constrained whole-loan selection on twelve 2015 candidate pools. [Chapter Four](docs/CHAPTER_FOUR.md) presents the findings and limitations. Loans chosen by the optimiser charged off more often than predicted (18.8% against 11.8%), and lost about USD 0.27 million against an estimated gain of 2.16 million, so treat its estimated values as optimistic. A follow-up correction closed the prediction gap in 2015, but it used outcomes a lender would not yet have known. A forecast of missed payments did not beat a simple baseline. The full source dataset and fitted model are stored separately from Git.

## Local workspace

Follow the [setup and sign-in guide](app/WORKSPACE.md) for a local FastAPI server with SQLite records, role-based access and audit history. The model-enabled dashboard works with either the server or the offline build. Open the server URL for account access and persistent records. The ordinary offline page keeps the batch in browser memory.

Officers save drafts, submit applications and respond to reviewer questions on their own records. Reviewers use **Pending reviews** to request clarification or record a simulated approval or decline with a reason. Both roles can follow the review history on records they can access. Reviewers can inspect all records and the audit log. The server binds to 127.0.0.1. Use synthetic applications on a trusted computer. Local files and database administrators sit outside the application's role controls.

Officers can [correct a saved application](app/WORKSPACE.md#correct-a-saved-application) while it is a draft or awaiting clarification. Saving a revision preserves the earlier record, marks it as superseded and creates a fresh draft. The comparison shows the reason and changed values side by side. Submit the revised draft separately for review.

Choose [Case timeline](app/WORKSPACE.md#follow-a-case-across-revisions) on any saved application to follow every linked version from draft to decision. The timeline shows who made each change, when it happened, which fields changed and what the officer and reviewer said. Jump to the latest version or open an earlier one for comparison.

For local workspace tests, install `python -m pip install -r app/requirements.txt 'httpx>=0.27,<1'` alongside the research dependencies, then run the usual test discovery command.

## Offline dashboard

Run `python app/build.py artifacts/dashboard.html` from the repository root and open the generated file in your browser. Choose a new filename for each build. Python's standard library and the committed aggregate reports are sufficient.

Choose a reference policy, a comparison policy and an issue period. The cards show the comparison policy and its change from the reference. Hover, tap or focus a group of bars for exact monthly values. The model tab covers the full 2015 test cohort. Portfolio controls apply to the sampled XGBoost pools. Annual charge-off shares use total charge-offs divided by total funded loans.

## Assess a new loan offline

After the verified replay, run `python app/build.py artifacts/assessment.html --model artifacts/replay/selected.joblib` in the same environment. Open the HTML, choose **Assess loan**, load the synthetic example and select **Calculate risk**. The builder verifies the model fingerprint before loading. Keep this generated file local because it includes the fitted model parameters.

Enter all 16 fields for a 36-month individual loan. Use the origination FICO midpoint, credit history in months and percentages in percentage points. Estimated loss equals principal times charge-off probability times the assumed 60% loss rate. The browser calculates locally. The model underestimated risk in 2015 and requires local validation before operational use.

## Plan a batch of applications

The model-enabled build opens **Batch planner** with six synthetic loans. Set the available capital and maximum total expected loss in USD. The planner recalculates immediately. With the example budget of $15,000, reducing the loss limit from $1,200 to $600 changes the selection from loans 2, 3 and 4 to loans 1 and 4.

Select **Add to my batch** to enter your own application. Supply the monthly instalment in addition to the 16 model inputs, then add the loan. Choose an application number to inspect or copy its inputs. Adding a copy creates a new entry. Use **Remove** to discard an entry. Switch between **My batch** and **Synthetic example** without mixing the two. Custom applications stay in memory for the current page and clear on reload.

The offline optimiser supports up to 20 whole loans. It maximises total expected net value under both limits. A loan outside the best mix may be individually affordable. The research model uses 36 equal monthly payments, a 10% term cost and a 60% loss rate on charged-off principal. Use these estimates for research review.

## Run a supervised portfolio review

In **Batch planner**, set the capital budget and maximum expected loss. Under **Portfolio risk review**, choose how much of the current plan's estimated net value to retain (1–100%, default 90%) and select **Run review**.

The offline review agent scores the active applications again, checks the original plan and searches for the lowest loss limit in cents that meets the target. It keeps the budget fixed. Each trial uses the whole-loan optimiser. The review checks the proposed allocation against both constraints and tests the next lower cent. If the original plan funds no loans, it reports that outcome and keeps the existing limit.

- **Download report** saves a standalone HTML comparison with application IDs, amounts, risk estimates and proposed selections. Open it in a browser and print to PDF if desired. It includes neither the trained model nor the underlying application forms.
- **Use … limit** applies the proposal to the local simulation. **Restore** reverses that change. Changing the batch or limits clears the review, so download a copy first.

In the synthetic example, a 90% target and $15,000 budget yield a $514.22 loss limit. This selects Demo 1 and Demo 4 and retains 93.37% of the original estimated net value. At $514.21 the best mix retains 80.94%.

## Ask about the active batch

The model-enabled dashboard includes an offline, rule-based **Plan assistant**. Try the suggested questions, or choose **Why?** beside a particular loan. The explanation compares the best plan with and without that loan when feasible. It describes the allocation decision. The underlying charge-off estimate comes from the fitted classifier.

- **Explain the plan** lists selected loans and totals.
- **Which loan has the highest risk?** compares estimated charge-off probabilities.
- **Why Demo 1?** checks feasibility and the estimated value of the best mix containing that loan.
- **What if the budget is $10,000 and the loss limit is $700?** previews both limits in USD. Specify either amount alone to keep the other at its current value.

The assistant recognises these question patterns and shows examples for unsupported requests. Previews are read-only. Edit the planner controls to change the actual plan. Answers clear when the batch or its limits change.

## Compare two lending policies

From the repository root, run the following with Python 3.10 or newer. The review uses the committed aggregate report and requires only the Python standard library.

```bash
PYTHONPATH=src python -m credit_risk review tighter_loss_limit
PYTHONPATH=src python -m credit_risk review higher_cost --reference base --month 2015-01
```

Omit `--month` for the full year. The change column subtracts the reference policy from the comparison policy before rounding. Each comparison uses the same candidate loans within each month. Scenarios are `base`, `smaller_budget`, `larger_budget`, `tighter_loss_limit`, `looser_loss_limit`, `lower_loss_rate`, `higher_loss_rate`, `zero_cost` and `higher_cost`.

## Intended workflow

1. Audit the full LendingClub accepted-loan dataset and document eligibility and limitations.
2. Compare Logistic Regression, Decision Tree, Random Forest, and XGBoost for charge-off risk prediction.
3. Use calibrated probabilities in constrained loan selection and allocation.
4. Add forecasting only if historical outcomes and exposure can be reconstructed without future information.
5. Integrate validated components into an explainable decision-support prototype.

LendingClub is international research data. Results must not be presented as validated for Ghanaian microfinance institutions without local evaluation.

## Start here

- [Technical audit](docs/TECHNICAL_AUDIT.md)
- [Architecture](docs/ARCHITECTURE.md) and [data dictionary](docs/DATA_DICTIONARY.md)
- [Model validation](docs/MODEL_VALIDATION.md), [risk methodology](docs/RISK_METHODOLOGY.md) and [optimisation methodology](docs/OPTIMISATION_METHODOLOGY.md)
- [Test report](docs/TEST_REPORT.md) and [changelog](CHANGELOG.md)
- [Development roadmap and current handoff](docs/DEVELOPMENT.md)
- [Methodology and acceptance criteria](docs/METHODOLOGY.md)
- [Project decisions](docs/DECISIONS.md)
- [Data handling](data/README.md)
- [Contributor and agent instructions](AGENTS.md)

## Planned layout

| Path | Purpose |
| --- | --- |
| src/credit_risk/ | Reusable data, modelling, optimisation, and forecasting code |
| configs/ | Versioned experiment and portfolio settings |
| notebooks/ | Exploration; reusable logic belongs in source modules |
| tests/ | Leakage, split, probability, optimisation, and integration checks |
| reports/ | Traceable metrics, figures, model cards, and research outputs |
| app/ | Offline portfolio dashboard and build script |
| docs/ | Requirements, methodology, decisions, progress, and research sources |
| data/ | Data instructions and manifests; large datasets stored externally |

The research modules and their tests are in `src/credit_risk/` and `tests/`.

## Runnable data audit (2026-11-21)

Python 3.10 or newer is required. The audit uses the standard library and needs no third-party packages. From the repository root:

```bash
PYTHONPATH=src python -m credit_risk audit /path/to/accepted_2007_to_2018Q4.csv.gz --output reports/my_audit.json
PYTHONPATH=src python -m unittest discover -s tests -v
```

Alternatively, install with `python -m pip install -e .`, then use `credit-risk audit INPUT --output OUTPUT` (also works on Windows without PYTHONPATH).

The command reads every record, computes a SHA-256 fingerprint, checks identifiers using a temporary disk database, counts all-column missingness and reports ordered exclusions and chronological cohort counts. CSV and gzip CSV are supported; the source must have its header on the first row. Blank lines are skipped. Empty/whitespace cells count as missing; other sentinel strings are not silently recoded. Reports never contain source loan IDs. Recognised all-empty-tail funding totals and the exact source section heading are counted under summary_rows; unknown undated records remain quality blockers.

Output files must be new, and the source cannot be overwritten. Exit status 0 means the scan completed without listed structural blockers; 2 means the report was written but quality blockers remain; 1 indicates failure. **A successful audit is not approval to train:** predictor validity and historical maturity checks remain outstanding. Keep the source unchanged during a run. Runtime and temporary disk use grow with input size; the original file is not loaded into memory.

Read [proposal reconciliation](docs/PROPOSAL_RECONCILIATION.md) before implementing later stages. Archived experiments are under `archive/preliminary/`; they are excluded from the active package.

## Prepare and evaluate the research cohort

Supply the original gzip file locally. A fresh GitHub clone needs a separate copy. The exporter checks the file's SHA-256 against the committed audit and writes a private compressed table with restricted permissions. The table contains sensitive loan-level research data and belongs under the ignored data/processed directory.

```bash
PYTHONPATH=src python -m credit_risk.cohort /path/to/accepted_2007_to_2018Q4.csv.gz data/processed/modelling.csv.gz reports/full_file_audit_2026_11_21.json
python -m pip install -e '.[models]'
PYTHONPATH=src python -m credit_risk.baselines data/processed/modelling.csv.gz
```

The feature table contains 16 candidate predictors from the proposal. Missing, negative or nonfinite numeric inputs are recorded as missing. Invalid FICO ranges and future credit-history start dates are also recorded as missing. Revolving utilisation above 100% is retained because balances can exceed credit limits. The exporter keeps the natural class distribution. Outcome, partition and issue month are metadata and are excluded from the predictor list. FICO and credit-history age use origination as the reference point. Field availability for live lending still requires verification.

The fixed baseline experiment fits preprocessing and models on development loans, fits sigmoid calibration on the calibration period and reports raw and calibrated metrics on validation loans. The final test cohort is reserved for evaluation after model selection.

## Four-model experiment

Install the modelling extra, then install XGBoost (the recorded Linux CPU run used `python -m pip install xgboost-cpu==3.4.1`). From the repository root:

```bash
PYTHONPATH=src python -m credit_risk.comparison data/processed/modelling.csv.gz artifacts/comparison-v1
```

Use a fresh output directory for each run. The command saves the selected pipeline, calibrator and validation threshold locally and writes aggregate metrics to comparison.json. The experiment compares two settings per classifier over two expanding development folds. Mean fold Brier score determines the setting. Validation Brier score determines the calibration method and winning classifier, with validation F1 determining the reporting threshold. The final portfolio optimiser should use the calibrated probabilities directly. Confusion matrices use actual classes as rows and predicted classes as columns in the order Fully Paid, Charged Off.

## Monthly portfolio experiment

Use the comparison environment with SciPy 1.9 or newer and the trusted locally trained model. Run from the repository root:

```bash
PYTHONPATH=src python -m credit_risk.portfolio data/raw/accepted_2007_to_2018Q4.csv.gz artifacts/comparison-v1/selected.joblib reports/full_file_audit_2026_11_21.json > artifacts/monthly_portfolios.json
```

Each 2015 month supplies up to 1,000 randomly sampled eligible loans. For each candidate, the model scores the original feature list and the solver separately uses principal and contractual instalment. Each run reports capital used, expected loss, hypothetical expected net value, observed charge-off share among selected loans, solver status and gap. Compare the optimiser with lowest-risk and highest-expected-value rankings and the mean of 100 random orderings under the same constraints. All benchmarks skip negative-value loans. The nine scenarios vary one budget, loss or cost assumption at a time. A positive solver gap gives a feasible incumbent with a stated bound on optimality.

## Check the selected loans against recorded outcomes

This check needs only the committed reports and Python's standard library:

```bash
PYTHONPATH=src python -m credit_risk.selection > my_selection.json
```

It compares predicted and observed charge-off rates among selected loans, with break-even rates for each policy. Two further checks need the original source file, the verified model and the replay environment:

```bash
PYTHONPATH=src python -m credit_risk.backtest data/raw/accepted_2007_to_2018Q4.csv.gz artifacts/replay/selected.joblib > artifacts/backtest.json
PYTHONPATH=src python -m credit_risk.evaluation data/processed/replay.csv.gz artifacts/replay/selected.joblib > artifacts/evaluation.json
```

The backtest measures losses and repayments from recorded cash flows, compares prediction errors across price bands, and tests a probability adjustment estimated on 2014 portfolios. The evaluation adds log loss, KS and Gini for all four classifiers. Both write aggregates only. Neither has yet been run on the real data.

## Measure portfolio risk

This needs only the committed reports, NumPy and SciPy:

```bash
PYTHONPATH=src python -m credit_risk.risk > my_risk.json
```

It estimates default correlation, simulates portfolio losses, applies stress tests and assigns risk grades. The [methodology](docs/RISK_METHODOLOGY.md) explains each result. Loss severity and default timing need the source file:

```bash
PYTHONPATH=src python -m credit_risk.outcomes data/raw/accepted_2007_to_2018Q4.csv.gz > artifacts/outcomes.json
PYTHONPATH=src python -m credit_risk.vintage artifacts/outcomes.json > artifacts/vintage.json
```

The second command applies the [forecasting gates](docs/DECISIONS.md) that were fixed before any real run. Their results are committed, so the forecast can be repeated without the source file:

```bash
PYTHONPATH=src python -m credit_risk.forecast reports/loan_outcomes.json > my_forecast.json
```

## Test the interest rate as a model input

This separate experiment adds the contractual interest rate to the published XGBoost settings and changes nothing else. The [protocol and decision rule](docs/DECISIONS.md) were fixed before any run on real loans. It needs the same private files and environment as the backtest:

```bash
PYTHONPATH=src python -m credit_risk.rate_experiment data/raw/accepted_2007_to_2018Q4.csv.gz artifacts/replay/selected.joblib > artifacts/rate_experiment.json
```

Read `decision_2014` first, then `test_change_from_published`. The command first confirms that it can reproduce the published test Brier score. The [results](reports/rate_experiment.json) support the rate model on 2014 loans. They do not alter any published result.

## Run every loan-level check in Google Colab

Open [the notebook in Colab](https://colab.research.google.com/github/ebbykay/integrated-credit-risk-system/blob/main/notebooks/run_private_checks.ipynb) and choose **Runtime → Run all**. It finds the source file in your Google Drive, trains the model again if `selected.joblib` is missing, and runs five checks: loss severity and default timing, a replay of the published portfolios, the interest rate experiment, the backtest and the extended metrics. Aggregate results are saved to `credit-risk-results` in your Drive. Loan records and the model stay in the Colab session.

The same workflow runs locally in the replay environment with `PYTHONPATH=src python -m credit_risk.private_checks FOLDER`, where `FOLDER` holds the source file.

## Verify a full replay

Use the original audited gzip file and a fresh output directory. The verified Linux run used Python 3.12.16, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, SciPy 1.17.0 and xgboost-cpu 3.4.1. Install these with `python -m pip install -r requirements-replay.txt`. From the repository root run

```bash
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m credit_risk.cohort data/raw/accepted_2007_to_2018Q4.csv.gz data/processed/replay.csv.gz reports/full_file_audit_2026_11_21.json
python -m credit_risk.comparison data/processed/replay.csv.gz artifacts/replay
python -m credit_risk.portfolio data/raw/accepted_2007_to_2018Q4.csv.gz artifacts/replay/selected.joblib reports/full_file_audit_2026_11_21.json > artifacts/replay/monthly.json
python -m credit_risk.verify data/processed/replay.csv.gz artifacts/replay
python -m credit_risk review tighter_loss_limit --report artifacts/replay/monthly.json
```

Verification checks the cohort and fitted model fingerprints, software versions, model metrics and all monthly results. Counts and identifiers must match exactly. Floating-point comparisons allow relative tolerance 1e-12 or absolute tolerance 1e-10. Different compression or serialisation environments may produce a fingerprint mismatch even with comparable metrics.

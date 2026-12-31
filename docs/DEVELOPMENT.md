# Development roadmap and handoff

Updated 2026-12-31.

## Current handoff

The four-model comparison, portfolio evaluation and Chapter Four results are complete. The `review` command compares recorded allocations by policy and issue month. The full replay passed. The dashboard supports historical comparisons and, with the verified model, individual assessment, batch optimisation, a rule-based plan assistant and supervised portfolio reviews. The optional local server adds officer and reviewer access, persistent application snapshots and an audit history. The [project audit](TECHNICAL_AUDIT.md) found that the optimiser's selected loans charged off at 18.8% against a predicted 11.8%. The real-data run on 30 December measured the consequences. Next, choose a remedy. The [roadmap](DEVELOPMENT_ROADMAP.md) holds the prioritised backlog. Validation on Ghanaian loans remains open.

## Completed

- Reconciled the polished proposal and inspected the earlier integrated code package.
- Preserved two original exploratory scripts in `archive/preliminary/`, with their methodological differences documented. Loan-level predictions were not imported.
- Implemented an installable Python package and CLI for streaming CSV/gzip audit, SHA-256 provenance, all-column missingness, disk-backed duplicate-ID checking, ordered sample exclusions and fixed chronological partition counts.
- Implemented synthetic tests for split boundaries, duplicates, unresolved labels, source summary rows, compressed/uncompressed equivalence, malformed schema and source/output overwrite protection.
- Added GitHub Actions checks for Python 3.10 and 3.12; remote execution status must be checked separately.

## Initial audit status (2026-11-21)

Data foundation implemented. See `reports/full_file_audit_2026_11_21.json` for the complete scan and `reports/DATA_AUDIT.md` for interpretation. Source records and original datasets are kept outside Git.

No final-study models have been trained. Earlier package models used a different sample and features. Do not reuse those metrics as final-study results. No final optimisation engine or interface has been implemented. Forecasting remains disabled.

## Checks performed this session

- `PYTHONPATH=src python -m unittest discover -s tests -v`: five tests passed on Python 3.12.
- `python -m compileall -q src tests`: passed.
- Editable installation and `credit-risk --help`: passed.
- Final audit exited 0; verified complete row count, proposal candidate counts, zero structural blockers and matching auditor source hash.
- Full-source audit executed against the 392,582,231-byte original compressed dataset. The first pass flagged an undated section heading; inspection identified the exact non-loan heading, which was added to the tested exclusion rule before the final rerun.
- Report includes the source SHA-256 and auditor source-code SHA-256. Exact counts and scan status are in the report.

## Planned work after the initial audit

Build and test the approved-feature transformation and modelling-cohort export. Validate field availability and essential ranges; derive FICO midpoint and credit-history age; exclude outcome and post-origination fields from predictors. Keep source record references private. Fit imputers and encoders only on development data.

Then implement Logistic Regression and Decision Tree baselines, followed by Random Forest and XGBoost, using the declared separate calibration and validation cohorts. Establish a reproducible environment for these dependencies. Do not tune against final-test outcomes.

## Remaining milestones

1. Predictor validation, cohort export and reproducible preprocessing.
2. Four-model training, calibration, validation-based selection and final evaluation.
3. Binary full-loan optimisation with constraint tests and benchmark comparisons.
4. Historical observability decision for time series; descriptive-only route if unsupported.
5. Integrated batch workflow, traceable reports and usability review.
6. Align academic chapters and presentation with actual results and verified references.

## Open evidence

Original data dictionary, licence and snapshot date; maturity of outcome labels at historical cutoffs; final Individual-only application rule; field-level availability; historical forecasting eligibility. The Word proposal was not edited during this session.

## 2026-11-24 implementation update

The private cohort export ran on the fingerprinted full source. All four partition counts matched the earlier audit. The aggregate export report includes missing or invalid feature counts. Six unit tests passed on Python 3.12. The baseline command fits two classifiers and evaluates calibration on the declared chronological cohorts. See reports/baseline_validation.json for the validation run. Next compare both baselines with Random Forest and XGBoost, tune on time-ordered development folds, and select calibration and thresholds on validation. Keep the 2015 outcomes reserved for the final evaluation.

## Four-model evaluation completed

Trained all four classifiers, selected XGBoost by validation Brier score and evaluated the locked choices on 282,787 test loans. Aggregate results and version details are in reports/four_model_comparison.json. Six unit tests passed, the F1 threshold check matched exhaustive enumeration on a small example, and the saved local model produced probabilities after reload. Next implement the binary portfolio allocation experiment with independent feasibility checks. Uncertainty estimates and calibration diagnostics remain for the final research report.

## Portfolio experiment implementation

The portfolio command connects the selected model to monthly 2015 candidate pools, a binary mixed-integer solver and three benchmarks. Added exhaustive small-case tests. The private source and model workspace was unavailable during implementation. The empirical portfolio run and verification of its aggregate report are pending. Reproduce with the README command in the model environment.

## 2026-11-25 portfolio validation

Eight tests passed locally and CI passed on Python 3.10 and 3.12 after selecting compatible XGBoost wheels. Ran the selected XGBoost model on twelve monthly pools of 1,000 loans each. All 108 monthly scenario solutions and the reported benchmarks passed independent capital and loss-limit checks. All solver statuses were 0 and the maximum relative gap was below 0.0001. Aggregate results, assumptions and input fingerprints are in reports/monthly_portfolios_2015.json. The base scenario selected 2,934 loans with hypothetical expected net value of USD 2,158,215. Sensitivity results refer to the same monthly candidates, so counts across scenarios must not be added. Next examine uncertainty and calibration diagnostics for the research report.

## 2015 calibration and uncertainty diagnostics

Reproduced XGBoost and Random Forest test Brier scores within 1e-8 on the same loans. Eight unit tests passed. XGBoost predicted 13.03% charge-offs on average against 14.88% observed. The 20–25% band averaged 22.14% predicted against 25.26% observed. This underprediction can understate the optimiser's expected losses. Test labels were used for evaluation only.

The XGBoost minus Random Forest Brier difference was −0.000094. A paired percentile bootstrap resampling the 12 issue months with replacement (10,000 draws, seed 42, fixed fitted models and loan-weighted scores) gave a 95% interval of [−0.000166, −0.000018]. This small advantage is conditional on the observed year and exchangeability of months. Training uncertainty and serial dependence are outside this interval.

Reproduce from the repo root with `PYTHONPATH=src python -m credit_risk.diagnostics data/processed/modelling.csv.gz artifacts/comparison-v1/selected.joblib reports/four_model_comparison.json`. Aggregate output is in reports/diagnostics_2015.json. Next incorporate calibration and the descriptive cohort decision into the results chapter and defence.

## Results chapter and defence notes

Added the [Chapter Four draft](CHAPTER_FOUR.md) and [spoken results segment](DEFENCE_RESULTS.md). Model metrics and annual portfolio scenario totals were drawn from the committed aggregate reports. Predictor importance and cross-classifier allocation comparisons are outstanding proposal objectives. The Word proposal and slides have not been revised in this step.

## Predictor importance and funding decisions

Completed both outstanding comparisons in [Chapter Four](CHAPTER_FOUR.md). The [aggregate results](../reports/model_decisions.json) record all five shuffles per predictor, allocation totals and six pairwise overlaps. Run `PYTHONPATH=src python -m credit_risk.model_decisions SOURCE_CSV_GZ data/processed/modelling.csv.gz artifacts/comparison-v1/selected.joblib reports` to print the report. Supply the audited compressed source file as the first argument.

## Portfolio policy review

Added the standard-library `review` command and updated the repository entry point documentation. A test run exposed an eager XGBoost import in the allocation module. Loading calibration code when model scoring starts lets the independent solver tests run without XGBoost. All ten local tests and syntax checks passed on Python 3.12. Verified a monthly review with third-party packages disabled and an annual comparison against the published totals.

## 2026-12-28 full replay

Retrieved the research modules and reference reports at ed0573a from GitHub into a clean workspace. Removed the random filename and timestamp from gzip exports. Two exports of the audited source produced identical compressed bytes for 589,249 loans. The original cohort fingerprint remains valid alongside the verified replay fingerprint. Diagnostics and model comparisons record the actual input hash.

All four test metric sets matched exactly. The selected XGBoost binary and the entire 108-result portfolio report matched the original bytes. The review command read the regenerated report and showed 605 fewer funded loans under the tighter limit. The new verifier passed, as did 13 local tests and compilation. See the [replay instructions](../README.md#verify-a-full-replay). Historical observability and Ghanaian validation remain open.

## Offline dashboard

Added an offline HTML builder using the two published aggregate reports. The default view compares the base policy with the tighter expected-loss limit. Chromium checks covered all 117 combinations of nine policies and thirteen issue periods against the monthly data, mobile navigation, all eight chart measures and the four-model table. All 14 local tests and compilation passed. The dashboard displays historical policy runs. New assumptions require a fresh optimisation run.

## 2026-12-29 individual assessment

Chromium probabilities on 1,000 complete 2015 test loans sampled with seed 42 differed from Python by at most 7.62e-8. Checked synthetic example, stale result clearing, account consistency, reset, portfolio navigation and 360px layout. All 15 local tests and compilation passed. Next, test synthetic applications together under explicit portfolio constraints. Ghanaian validation remains open.

## Offline batch planning

Added a six-loan synthetic example and separate session-only custom batches. The two dollar limits apply to the entire batch. Chromium tests checked desktop and mobile controls, adding, inspecting and removing applications, invalid and zero limits, the 20-loan boundary and the aggregate-only dashboard. The browser matched the Python solver's objective within USD 0.000001 across 50 generated batches (seed 42). All 16 local unit tests and compilation passed. The cross-language test uses Node when available.

Next, evaluate the form and lending assumptions with a practitioner. Calibration on local data and reliable historical forecasting inputs remain open.

## Plan assistant

Added offline explanations, risk ranking and dollar-limit previews to the model-enabled batch planner. The default synthetic plan selects Demo 2, 3 and 4. Requiring Demo 1 reduces estimated net value by $64.64. All 19 local tests and compilation passed. Browser checks covered both batch modes, aggregate-only mode, mobile layout, invalid limits, stale-answer clearing and a repeat comparison with the Python solver across 50 generated batches.

Next, evaluate the questions and explanations with prospective users. The assistant currently supports a fixed set of question patterns. Local calibration and historical observability remain open.

## Supervised portfolio review

Added local model rescoring, adaptive loss-limit search, proposal validation, report downloads and explicit apply and restore controls. All 21 local tests passed, including a comparison with independent subset enumeration on 44 generated and boundary cases. Chromium checks covered the demo, custom applications, 100% retention, zero loss capacity, invalidation, mobile layout, aggregate-only mode, apply and restore. The demo report opened independently and printed on one A4 page.

Next, review whether users understand the distinction between a stricter limit and lower expected losses. Local calibration, user evaluation and historical outcome timing remain open.

## Local research workspace

Added the [local sign-in and records workflow](../app/WORKSPACE.md). The application validates model inputs, saves immutable snapshots and commits each save alongside its audit event. The form recalculates the risk estimate when an application is reopened. The browser planner remains session-only. Server tests exercise officer isolation, reviewer permissions, failed login, expiry, logout, request replay, rollback and malformed fields.

All 25 local tests passed and Python compilation succeeded. Chromium tests confirmed persistence across a server restart, reviewer access, a second officer's empty list, an application returned to the planner, mobile audit layout and standalone dashboard operation. The extracted package also created an account and served the sign-in page from the CLI. Hosted CI and Windows execution remain unverified.

Next, define a review queue with explicit officer submission and reviewer feedback, preserving the distinction between simulations and lending decisions. This prototype assumes a trusted local filesystem and synthetic cases. Local model calibration and historical outcome timing remain open.

## Officer submissions and human review

The [workspace guide](../app/WORKSPACE.md) covers the review process and upgrade. Saved applications start as drafts. Officers can submit and respond to requests for clarification. Reviewers can filter the queue, ask questions and record a final simulated decision. Existing records and accounts survive an upgrade.

All 28 local tests passed. Tests covered role and ownership boundaries, older databases, invalid transitions, duplicate requests, rollback and simultaneous reviewer decisions. Python compilation passed. The extracted download passed a Chromium exercise with two synthetic records, both final outcomes, a clarification across a server restart, cancellation of a decision, mobile layout and the audit log. Windows and hosted CI were not verified during these local checks.

Next, link corrected drafts to their original applications so a reviewer can compare changed fields and see which record supersedes another. The prototype remains local and synthetic. Ghana calibration and historical outcome timing remain open.

## Linked application revisions

Officers can correct an eligible record, preview changes and explain why its replacement is needed. Reviewers see the changed fields beside the corresponding previous values, including the monthly instalment. Both roles can follow links in either direction. Superseded versions keep their earlier review notes and cannot be submitted or actioned again.

All 32 local tests passed. Revision checks covered ownership, concurrent saves, retries, unchanged values, invalid or stale requests, rollback, a three-version chain and an upgrade retaining a pending review. Python compilation and the JavaScript syntax check passed. Chromium tests against the extracted package covered the original review flow, a cancelled correction, a revised submission, comparison after restart, navigation between versions and approval at a 375-pixel viewport. Windows execution remains unverified.

Next, add a single case timeline spanning all revisions, with submission dates, reviewer questions and decisions visible together. The current comparison covers adjacent versions only. The local prototype remains for synthetic research cases. Ghana calibration and historical outcome timing remain open.

## Unified case timeline

Open [Case timeline](../app/WORKSPACE.md#follow-a-case-across-revisions) from any saved version. A single view groups submissions, questions, replies, corrections and decisions by application version. Each entry identifies the account and UTC time. The heading shows the original case number and latest status. Users can jump to the newest version or open an earlier record for comparison.

All 35 local tests passed. New coverage includes a 23-version case, identical timestamps, unrelated applications, both final outcomes, audit entries and cross-officer access restrictions. Python compilation and the JavaScript syntax check passed. Chromium checks on the extracted package covered the original workflow, a revision across a restart, refresh, a jump to the latest version on a 375-pixel viewport, feedback preservation on cancelled navigation and literal rendering of markup in notes. Windows execution remains unverified.

Next, add a case list with one row per linked case, search by application number and filters for the latest review status. The records list still shows each version individually. This prototype uses synthetic cases. Ghana calibration and historical outcome timing remain open.

## Case list

**Records** now shows [one row per linked case](../app/WORKSPACE.md#find-a-case), with search by any version's application number and a filter on the newest status. The version list remains available from the same window, and its endpoint is unchanged. No database change is needed. Cases with inconsistent ownership are left out, as the timeline refuses to open them.

All 51 local tests passed on Python 3.12. New tests cover linked and single cases, paging, combined filters, officer isolation, invalid numbers and inconsistent links. A Chromium run with synthetic records covered saving, revising, searching, filtering, opening and submitting as an officer at 1280 pixels, and the pending queue as a reviewer at 375 pixels. The query took under 10 ms with 10,000 stored applications.

The next entry was written before this work and still lists the case list as planned.

## Repository audit and selection risk

Audited the repository at 4224168 and recorded findings and a backlog in [TECHNICAL_AUDIT.md](TECHNICAL_AUDIT.md). Added `credit_risk.selection`, which compares predicted and observed risk among selected loans from the committed reports. Revised Chapter Four and the defence notes with the result. The dashboard, batch planner and downloaded review now show it.

Added `credit_risk.backtest` and `credit_risk.evaluation` for the private data. Both were tested on synthetic loans only. In that test the lender prices a risk the model cannot see. The backtest detected the resulting error, and the 2014 multiplier reduced it without removing it. This shows that the code works and says nothing about LendingClub loans.

The shared allocation helpers gave identical selections and reports to the previous code on 40 random pools. A full replay of the published results is still needed after this refactor. Fixed a server error on oversized record identifiers.

All 49 local tests passed on Python 3.12, and the selection tests passed on 3.10 and 3.11. Chromium checks covered the aggregate dashboard and, with a synthetic stand-in model, the planner and downloaded review at 1280 and 375 pixels.

Blocked: the source file and fitted model were not available in this session. The case list described above remains planned.

## Interest rate experiment

Added `credit_risk.rate_experiment` under the [protocol in the decisions log](DECISIONS.md). It tests whether giving the model the interest rate narrows the gap among selected loans. The published model and reports are untouched.

Tests cover a synthetic lender whose rates reflect hidden risk and one whose rates are random. The second exposed a weakness in the first version of the decision rule, which has been replaced. All 57 local tests passed on Python 3.12. These runs show that the method can detect an effect and resist noise. They give no evidence about LendingClub loans.

Next, run the backtest, the extended evaluation and this experiment together on the private source and model. Commit the three aggregate outputs to `reports/` and update Chapter Four with whichever result appears.

## One-click private checks

Added `credit_risk.private_checks` and a [Colab notebook](../notebooks/run_private_checks.ipynb) that run the three loan-level checks from the files in Google Drive. Tests cover a zipped download, a missing model, a resumed run, a failed step and a wrong file. The notebook was executed locally with a stand-in for Drive. It has not been run in Colab, where a different environment could rebuild a model whose fingerprint differs from the published one. `status.json` records whether the fingerprint and metrics match.

## Risk engine and engineering baseline

Added `credit_risk.risk`, which estimates default correlation, simulates portfolio losses, applies stress tests and assigns grades from committed reports. The simulation makes chance a very unlikely explanation for the selection gap. Added `credit_risk.outcomes` and `credit_risk.vintage` to measure loss severity, exposure, default timing and vintages from the private file. Forecasting gates were recorded in DECISIONS.md and pushed before any real run.

Retrieved the fitted model from private storage. Its fingerprint matches the published model, and the dashboard built from it reproduced every figure in the README's batch planning example. The source file exceeds the connector's 10 MB limit.

Added status, roadmap, architecture, data, validation, risk, optimisation and test documents. The project audit is now TECHNICAL_AUDIT.md, and its backlog moved to the roadmap.

All 74 local tests passed on Python 3.12. The risk, outcome and selection tests also passed on 3.10. No new code has run on the real loan file.

Next: run the [Colab notebook](../notebooks/run_private_checks.ipynb), then report the interest rate experiment, measured loss rates and forecasting gates.

## Real-data results (2026-12-30)

The project owner ran the notebook in Colab. All five steps finished, the source, cohort and model fingerprints matched, and the published portfolios were reproduced. Results are in `reports/`.

- Selected 2015 loans returned USD −267,418 against an estimated 2,158,215. Extra charge-offs and early repayment lowered the result. A smaller loss per charge-off raised it.
- The fixed rule supported adding the interest rate. It halves the 2015 selection gap and does not close it.
- The time series gates passed, the first one narrowly. The specification was pushed as ffab53c before any forecast on real loans. The candidate failed. A separate calculation reproduced the observed and age-only rates.
- Commit ffab53c included one failing test, which assumed that no false alarm could occur on a particular synthetic sample. The test now compares the size of the gain. The specification and forecast code did not change.

Next: approval to replace the 60% loss and full-repayment assumptions, then a survival model for default and early repayment.

## Measured loss and repayment rates (2026-12-30)

The project owner approved replacing the 60% loss and full-repayment assumptions with rates measured before 2015. Added `credit_risk.measured_rates` and a notebook step. The plan in DECISIONS.md was written before any real run and warns that the change may favour riskier loans. The original policy matched the previous code on 25 random pools. All 82 local tests passed on Python 3.12.

The project owner then ran the new step in Colab. It reproduced the original policy exactly. Realised net value fell from USD −267,418 to −537,039, so the change was not adopted. The dashboard keeps the original assumptions.

Next: approval to correct the probabilities of selected loans, with a rule fixed on 2014 loans first.

## Correction for selected loans (2026-12-30)

The project owner approved building and testing a correction. Added `credit_risk.correction` and a notebook step. It adds the interest rate, then shifts every estimate by the error seen among loans selected in the previous six months. DECISIONS.md holds the two rules, written before any real run. The setup code of `rate_experiment` is now shared, and a test confirms that both earlier experiments give the same portfolios as before. All 88 local tests passed on Python 3.12.

The project owner then ran it in Colab. The correction passed its rule and closed the 2015 gap. The measured rates failed theirs. DECISIONS.md holds the figures and limits. Nothing was adopted.

Next: confirm the correction on unused loans, and build a version limited to outcomes known at each date.

## 2026-12-31 session: analyses for the final chapters

- Added `credit_risk.thesis_analysis` with loan characteristics, the effect of calibration on selection and a loss-limit frontier. Definitions were recorded in DECISIONS.md before any run on real loans.
- Added the step to the private notebook, and tests for the functional checks listed in Chapter Three.
- All 97 tests passed locally.
- **Blocker:** the analyses need one notebook run by the owner, because the source file is private.
- **Next:** review `thesis_analysis.json` and add its tables to the final report.

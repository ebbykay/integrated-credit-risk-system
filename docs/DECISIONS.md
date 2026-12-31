# Project decisions

## 2026-11-19: Repository is the continuing development home

User direction: all project development updates belong in this repository for continued future work.

Implication: maintain requirements, decisions, code, configuration, validation, and progress here. Large datasets and model artifacts may live externally with versioned manifests and access instructions.

## Development baseline pending asset reconciliation

- Scope combines classification and constrained portfolio optimisation.
- Candidate classifiers: Logistic Regression, Decision Tree, Random Forest, XGBoost.
- Time-series forecasting is conditional on historical data validity.
- LendingClub is the available international research dataset; Ghanaian applicability requires separate evidence.
- Model quality and business benefits must be supported by actual experiments.
- The title may retain Time Series Analysis while documentation states its conditional scope.

These points reflect the current project direction; inspect the latest proposal and feedback before finalising implementation details.

## Open decisions

- Prediction point and eligible feature whitelist.
- Exact target/status mapping, outcome horizon, and cohort maturity rules.
- Chronological split dates and calibration strategy.
- Binary selection versus partial allocation.
- Budget, concentration constraints, loss assumptions, and return horizon.
- Historical forecasting eligibility.
- Interface and deployment requirements.

Resolve these with evidence and record rationale, consequences, and relevant commits here.

## 2026-11-21: Implement the data foundation against the polished proposal

The proposal's provisional 36-month, 2012–2015 cohort and four chronological partitions supersede the earlier unspecified dates. The first implementation limits applications to Individual, reports all exclusions and labels counts as preceding predictor validation. Duplicate loan IDs block downstream readiness rather than silently permitting training.

Binary full-loan selection supersedes the earlier open choice of partial allocation. The first product is a local batch pipeline. See PROPOSAL_RECONCILIATION.md for financial assumptions and unresolved forecasting issues. Forecasting stays disabled and model readiness stays false until their respective evidence checks are completed.

Earlier package scripts are archived unchanged and separated from active code. Their previously reported results are not promoted into final-study results.

## 2026-11-24 research baselines

Use the 16 candidate predictors listed in reports/cohort_features.json. Derive credit age in months and average the two origination FICO bounds. Preserve all eligible rows and impute missing numeric values from the development median. Use a fixed shallow tree and regularised logistic regression for the first validation run. Defer classifier tuning, threshold selection and final testing to the four-model comparison. Calibration method selection remains open.

## Four-model comparison protocol

Use Brier score for selection because the allocation model takes charge-off probabilities as inputs. Compare depths 5/8 for Decision Tree, 8/14 for Random Forest and 3/5 for XGBoost, and C values 0.1/1 for Logistic Regression. Fit expanding development folds through December 2012 and June 2013, evaluating on the following six months each time. Choose among unadjusted, sigmoid and isotonic probabilities on validation. Freeze all choices before evaluating 2015. Treat this as a retrospective experiment on resolved US loans.

## 2012–2015 cohort analysis and forecast feasibility

Use retrospective cohort description for this dataset. The audited series records eventual outcomes grouped by month of issue. Historical availability of those labels at each forecast origin has not been established. The 2012–2013 development period provides only 24 issue months against the proposed minimum of 36 observable months. Reconsider forecasting if a dated performance history and a suitable evaluation window become available.

Annual charge-off shares among eligible resolved loans were 5,903/43,470 (13.58%) in 2012, 12,378/100,422 (12.33%) in 2013, 22,315/162,570 (13.73%) in 2014 and 42,089/282,787 (14.88%) in 2015. These figures aggregate monthly counts in reports/full_file_audit_2026_11_21.json.

## Offline portfolio review

Use a self-contained local HTML file so a reviewer can explore verified comparisons without installing modelling dependencies or accessing loan records. Restrict controls to recorded policies. Keep the full-cohort model metrics separate from the sampled XGBoost allocations.

## 2026-12-29 selection risk

Report predicted and observed charge-off rates among selected loans beside every portfolio result. Cohort calibration does not show whether an expected-loss limit works, because the optimiser chooses which errors matter. Estimated net value must not be presented as achievable return.

Keep the published allocations and feature policy unchanged. Payment and recovery fields may be read for evaluation and never as model inputs. The backtest estimates a probability multiplier on loans selected from July–December 2014 and applies it unchanged to 2015. This is an additional experiment and does not replace the published results.

Awaiting approval: adopting a model that uses the contractual rate, charging the term cost on charged-off loans, and discounting cash flows. The 2015 outcomes have now informed this analysis, so a later remedy evaluated on them must be described as a follow-up.

## 2026-12-29 interest rate experiment protocol

The project owner approved testing the interest rate as a separate experiment. The published model, its 16 features and all published results stay unchanged. This protocol was written before any run on real loans.

**Question.** Does adding the contractual interest rate reduce the gap between predicted and observed risk among the loans the optimiser selects?

**Design.** Fit the published XGBoost settings on the same 2012–2013 loans with one added input, `int_rate`. Calibrate with the sigmoid method on January–June 2014. Apply the base policy to the same monthly pools. Compare against the published model, a model using the rate alone, and the published model with the 2014 probability multiplier.

**Rule, using July–December 2014 only.** The rate model is supported if both conditions hold:

1. The 95% interval for the paired change in Brier score lies below zero (across loans).
2. Its selection gap is smaller in absolute size, and the 95% interval for the change lies below zero (resampling issue months).

**Reporting.** Report the 2015 selection gap and realised net value with paired month intervals, whichever way the rule falls. The 2015 outcomes prompted this question, so these results are a follow-up and not an untouched test. Six validation months give an imprecise interval. Any adoption needs separate approval.

An earlier version of the rule compared point estimates. On synthetic lenders whose rates were random, it wrongly supported the rate model in 4 of 25 cases. The rule above did so in none, and still supported it in all 25 cases where the rate carried strong risk information. A weaker real effect could be missed.

**Interpretation limits.** The rate is known when the optimiser runs, because the instalment already depends on it. It also contains the lender's own risk assessment, so a gain would partly reflect LendingClub's judgement. An institution could use such a model to choose among priced loans, but not to set the price itself. The Brier interval treats loans as independent.

## 2026-12-29 risk component definitions

Measure loss components on resolved 36-month loans, using payment and recovery fields for evaluation only. For charged-off loans, exposure at default is the funded amount less principal repaid. Loss given default is one less net recoveries over that exposure, without discounting. The cash loss rate also counts interest and fees received before default, over the funded amount. That rate corresponds to the optimiser's 60% assumption. Report all three, because substituting one for another would misstate losses.

Estimate portfolio loss variability with a one-factor Gaussian model. Estimate its correlation from the 36 issue-month cohorts of 2012–2014, and show the Basel "other retail" formula beside it for comparison. The estimate covers a benign period and is a lower guide to downturn risk. Neither is a regulatory capital calculation. Measured loss rates do not replace the 60% assumption without separate approval.

## 2026-12-29 time series gates

Written before default timing was measured on real loans. The source has no default date. The month of the last recorded payment is the proposed stand-in, and the first missed instalment falls in the following month.

Forecasting may proceed only if every gate passes:

1. For at least 90% of dated charge-offs, months from issue to last payment agree within two months with the number of instalments paid. Payments recorded after charge-off would break this agreement.
2. At most 1% of charge-offs lack a usable date.
3. At least 48 consecutive calendar months have 5,000 or more loans at risk, after dropping the last six months for reporting delay. This allows 36 months to fit and 12 to evaluate.

If they pass, forecast the monthly first-missed-payment rate with rolling origins. Use only outcomes known at each origin, allowing for charge-off delay. Compare against the last value and an age-only baseline, because the raw rate mostly follows the age of the loan book. A model that does not beat both is reported as unsuccessful. If any gate fails, keep to descriptive vintage analysis and settle the title with the supervisor.

Published accounts of LendingClub's charge-off delay differ, so calculations of what was known at each date use four, five and six months after the last payment.

## 2026-12-30 forecasting specification

The gates passed on the real file: 90.5% timing agreement against 90% required, 0.4% undated and 103 usable months. The first gate passed narrowly, and 2015 loans alone reached 89.7%.

The gates did not fix the model, horizon or error measure. This entry does. It was written after viewing the whole-history default index, and before producing any forecast on real loans.

- **Target.** The share of loans at risk that first miss a payment in a given month, among loans issued by the forecast origin. The composition of the book is projected, not taken from the future.
- **Candidate.** Age-specific default rates multiplied by an index forecast. The index forecast is a direct first-order autoregression on its logarithm.
- **Baselines.** The last known monthly rate, and age-specific rates alone. A six-month average of the index is reported for information.
- **Primary comparison.** Three months ahead, with charge-offs known five months after the last payment. Horizons of one and six months and lags of four and six are sensitivity checks.
- **Rule.** Forecasting succeeds if the candidate lowers mean absolute error against both baselines and both 95% intervals lie below zero. Intervals resample six-month blocks 10,000 times.

The rule is strict. On synthetic loan books shaped like this one, it never declared success in 72 cases with a real calendar pattern, and did so wrongly in 3 of 48 cases without one. Simpler candidates tried on synthetic data did no better. A failure therefore means that no gain was shown. It does not mean that conditions never changed.

At least 36 usable months must be known at each origin. The last six usable months are dropped. Unresolved loans are excluded throughout, which a lender forecasting at the time could not have done.

## 2026-12-30 measured loss and repayment rates

The project owner approved replacing two assumptions in the base policy. Written and pushed before the rerun on real loans.

| Assumption | Original | Measured on loans issued before 2015 |
|---|---:|---:|
| Loss of principal on charge-off | 60% | 35.9% |
| Contractual payments received from repaid loans | 100% | 96.9% |

Everything else stays the same: the model, 2015 pools, 25% budget, 10% loss-limit share and 10% term cost. The original results remain the published ones. This is a follow-up, because the 2015 outcomes have already been studied. The measured rates also use some outcomes that were not known by January 2015.

**Expected effect.** The change lowers the value of safe loans and raises the value of loans with a charge-off probability above roughly 13%. The model understates risk most among expensive loans, so the new policy may select riskier loans and return less. More accurate assumptions do not guarantee a better selection.

**Reporting.** Report realised net value and the selection gap against the original policy, with 95% intervals from resampling issue months. Claim an improvement only if the interval for realised net value lies above zero. Report the optimiser against both simple rankings in the same way. The dashboard and planner keep the original assumptions until these results have been reviewed.

**Result.** The follow-up ran on real loans after this plan was pushed. Realised net value fell from USD −267,418 to −537,039, a change of −269,621 (95% interval −483,052 to −23,273). The change in the selection gap was uncertain (0.7 points, −0.4 to 1.6). The optimiser fell clearly behind ranking by expected value and uncertainly behind lowest risk first. The recommendation is to keep the original assumptions in the published policy and dashboard until the probabilities are corrected. [Report](../reports/measured_rates.json)

## 2026-12-30 correction for selected loans

The project owner approved building and testing this correction. Written and pushed before any run on real loans. The 2014 and 2015 outcomes had already been studied, so neither period is untouched.

**Correction.** Two steps:

1. Add the contractual interest rate to the published XGBoost settings, as in the earlier experiment.
2. Add one constant to the log-odds of every loan. It is set so that predicted and observed charge-offs agree, by principal, among the loans the optimiser would have selected in the previous six months.

January–June 2014 sets the constant for July–December 2014. July–December 2014 sets it for 2015. No period corrects itself. January–June 2014 also calibrates the model, so its error there may be understated.

**First rule, July–December 2014, original assumptions.** The correction is supported if both hold against the published model:

- The selection gap is smaller in size, and the 95% interval for its change lies below zero.
- Realised net value is not lower.

**Second rule.** Only if the first passes, the measured loss and repayment rates are supported together with the correction if they raise realised net value in the same period. For 2014 these rates come from loans issued in 2012–2013. For 2015 they come from all loans issued before 2015.

**Reporting.** Report 2015 whichever way the rules fall. Show the model, the interest rate alone, the shift alone and both together, so that each part can be judged. Claim a gain in realised net value only if its 95% interval lies above zero. Show capital used and return on capital, because funding fewer loans can shrink a loss without choosing better loans. Adoption needs separate approval.

**Check on synthetic lenders.** At the real pool size, the first rule passed in 13 of 16 cases where the extra input carried risk information. In 12 cases where it carried none, the rule passed 11 times, because the shift alone removed most of the gap. A pass therefore does not show that the interest rate helped. Only the separate comparisons can.

**Result.** The run finished on real loans after this entry was pushed (b84577b), and its uncorrected portfolios matched both earlier reports exactly.

- First rule: **passed**. The 2014 gap changed by −2.9 points (95% interval −4.1 to −1.8), and realised net value by USD +109,455 (−41,706 to 259,757). The shift was near zero in 2014, so the interest rate earned this pass.
- Second rule: **failed**. The measured rates changed realised net value by USD −74,396 (−134,871 to −21,282). The original assumptions stay.
- 2015 follow-up: the gap was −0.5 points (−1.9 to 1.0). Realised net value changed by USD +332,669 (45,347 to 657,297), which meets the recorded standard for claiming a gain.

The shift for 2015 depends on outcomes not known at the time. The correction has not been adopted in the published policy or the dashboard. [Report](../reports/correction.json)

## 2026-12-31 analyses for the final chapters

The proposal promised three analyses that no earlier report contains. Their definitions were recorded before the run.

- **Characteristics.** All 589,249 loans. Numeric fields are cut into five bands of similar size. Each has medians by outcome, a standardised mean difference and a one-variable ROC-AUC. Categories show loans and charge-off rates. Income is crossed with debt-to-income in thirds. The lowest and highest bands are compared in each year. These describe associations and choose nothing.
- **Calibration and selection.** Each classifier's raw, sigmoid and isotonic probabilities select from the same 2015 pools under the base policy. The report gives overlap with the raw selection, predicted and observed charge-offs, realised net value, and recorded outcomes valued at the assumed gains and losses.
- **Loss-limit frontier.** XGBoost. Limits at 25%, 50%, 75% and 100% of the expected loss chosen with capital as the only limit.

The 2015 outcomes have been studied before, so these are descriptive follow-ups. No model, policy or threshold will change because of them.

## 2026-12-29 research assessment

Embed the verified model's standardisation, categories, trees and sigmoid coefficients only when requested at build time. Require complete inputs. Display probabilities and expected loss without using the classification threshold for approval. Keep applications out of stored reports.

## Offline whole-loan selection

Limit interactive batches to 20 loans so the browser can enumerate feasible combinations locally. Use integer cents for capital, unrounded expected losses for the loss constraint and the portfolio module's objective. For principal A, monthly instalment M and calibrated charge-off probability p, expected net value equals (1 − p) × (36M − 1.10A) − 0.60pA. Exclude nonpositive contributions and allow an empty portfolio. Monthly payments enter only the objective. Applications stay in memory, isolated from historical results.

## Offline plan explanations

Use a deterministic question parser with explicit USD amounts. Compute previews locally on the active batch without changing the controls. Explain allocation trade-offs by excluding a selected loan or requiring a feasible, positive-value omitted loan and rerunning the optimiser. Report individual constraint violations and nonpositive contributions directly. A tie can admit multiple optimal plans. These calculations describe portfolio selection and do not attribute a borrower's risk score to individual features.

## Supervised review policy

The review agent uses the verified classifier and a deterministic goal-directed search. Its goal is the lowest expected-loss ceiling, in USD cents, that preserves a user-selected share of the original optimal estimated net value. The 90% starting point is illustrative. The optimiser can always reuse a feasible allocation under a looser limit, so the best achievable value is non-decreasing with the limit. This permits binary search and an explicit one-cent boundary check. The original budget, 60% loss rate and 10% term cost stay fixed. The user decides whether to apply a proposed limit to the local simulation. Exported reports label synthetic batches and contain estimates for human review.

## Local accounts and application history

Store account credentials as salted scrypt hashes and use expiring, revocable sessions with a separate per-session request token. Provision accounts from the local command line. Officers can create snapshots and read their own records. Reviewers can read all records and inspect access events. Only explicit saves persist application inputs and the proposed instalment. The browser scores reopened records with the loaded model. Saving a changed application creates a new snapshot.

SQLite transactions couple saves and audit events. Request keys are unique per officer to make retries safe. The server binds to loopback and relies on local operating-system file access controls. The audit table records application-level activity and can be modified by a database administrator.

## Human review of synthetic applications

Keep review events separate from the saved inputs. An application without events is a draft, including any record saved before this feature. Only its officer can submit it or respond to a question. Changing loan inputs creates a separate draft. A reviewer must record feedback to request clarification, approve or decline a pending submission. A final decision closes the simulation for that application. Neither the score nor a portfolio selection can trigger a review action.

Derive status from the latest event. Each write checks the version seen by the user and commits the new event and audit entry in one SQLite transaction. A repeat of the same action by the same user at the same version with the same note can be retried safely. A conflicting action requires the user to reopen the record. Keep note text in the review history and out of the general audit log.

## Linked corrections

Officers can replace their own drafts and records awaiting clarification. They must change at least one validated input or the instalment, provide a reason and save a new draft. A text-only response continues the existing review. Pending submissions require reviewer feedback before correction. Final decisions stay closed.

Each revision links one earlier record to one new record. A unique successor and increasing application IDs prevent branches and cycles. The queue displays Superseded when a successor exists, preserving the original review history. The new draft needs explicit submission. A single transaction checks the original review version and ownership, saves the application, creates the link and writes the audit entries. Retrying an identical save returns the existing ID. We never infer links between earlier independent records from similar loan values.

The comparison uses the two saved sets of inputs. Correction reasons stay in the application view and are excluded from the general audit log. This change leaves model training, scoring and portfolio selection unchanged.

## Unified case history

Use the original application ID as the case number. Build the timeline on demand from explicit revision links, saved applications and review events. A correction starts a new version. A reply with unchanged inputs stays in its current version. Independent records stay separate even if they have identical fields.

Follow the version chain and then the review sequence within each version. This preserves the workflow order when several events share a timestamp. Display recorded UTC times. No new history table or migration is required.

A timeline read checks access to the selected application and rejects inconsistent ownership across the chain. It returns changes by field name, correction reasons and review notes. Amounts and other structured input values stay in the individual application view. One audit entry records each successful timeline request without copying the notes.

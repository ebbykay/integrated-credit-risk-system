# Proposal reconciliation — 2026-11-21

Source: `Ebenezer_Kwakye_Integrated_Credit_Risk_Proposal_Polished.docx`, inspected in the comparison preceding this development session. SHA-256: `baec6384c38930593eb7d251c16fd274845db9e2f74b77a9085d60e14ce30d0f`. This document records implementation choices, not changes to the Word proposal.

## Adopted development baseline

- Provisional cohort: 36-month loans issued 2012–2015, exact Fully Paid and Charged Off labels.
- Individual applications only for the first audit; this explicit implementation assumption is pending final population approval and feature audit.
- Development 2012–2013; calibration January–June 2014; validation July–December 2014; final test 2015.
- Preserve natural class prevalence. Probability calibration addresses reliability; it is not a substitute for assessing minority-class performance.
- Compare four classifiers; exclude grade, sub-grade, interest rate and instalment from the main predictive features. Instalment can be a separate scenario input.
- Binary full-loan selection. Planned objective: sum(x_i * ((1-p_i)*G_i - p_i*D_i)), with G_i = 36*M_i - L_i - c*L_i and D_i = g*L_i. Constraints: sum(L_i*x_i) <= B; sum(p_i*D_i*x_i) <= K.
- Proposed baseline assumptions: budget 25% of pool principal, loss limit 10% of budget, adverse loss rate 60%, term cost 10%. All hypothetical, not observed profit.
- Single-machine batch pipeline first; interface deferred.

## Issues resolved for development

1. Retain the repo's existing system title pending explicit title selection; do not reintroduce rejected title wording.
2. Superseded on 2026-12-30: dated records allowed a forecast test, which was unsuccessful. See DECISIONS.md. The earlier position was: forecasting remains disabled. The 2012–2013 development period supplies only 24 monthly cohorts, below the proposal's 36-observation gate. A separately justified, historically observable series and forecast evaluation design are required. Do not expand the sample or claim forecasting merely to satisfy length.
3. Internal pseudonymous record references may support local traceability; public/shared outputs contain aggregate results, not source identifiers.
4. Candidate counts are provisional until predictor validity checks are implemented. The audit does not imply model readiness.
5. Inspecting final-test eligibility and completeness is permitted for the data audit. Do not use its outcome distribution to choose models, features or thresholds.

## Legacy reconciliation

See `archive/preliminary/README.md`. Earlier code and results are exploratory and differ from the current specification. They are not final-study evidence. The new auditor is a fresh, separately tested implementation because the package has a historical audit report but no reusable full-file audit script.

## Still unresolved

Verify source licence, original data dictionary, snapshot date, field availability at the decision point, predictor range checks and cohort maturity. References were not freshly verified in this coding session. The proposal remains unchanged.

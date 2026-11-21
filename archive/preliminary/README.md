# Archived preliminary experiments

These two scripts are preserved unchanged from `lendingclub_integrated_project_package.zip` for research provenance. They are not the active pipeline and should not be run as the final study.

Package SHA-256: `41bddb87f8a1c92cc4b83851223881697b8d21283b5c5e83eacf164e6599ad43`.

Important differences from the polished proposal:

- Training uses 2009–2015, validation 2016 and testing 2017; no separate calibration split.
- Training uses interest rate and instalment as predictors, which the revised main model excludes.
- Actual code samples 12% per 250,000-row chunk, but its generated metadata incorrectly says 24% per 150,000-row chunk.
- Hard-coded `/mnt/data` paths make reproduction environment-dependent.
- Forecast experiments use eventual outcomes grouped by issue month; this does not prove historical observability.
- Optimisation uses equal-principal, fixed-margin illustrative economics and a fixed selection count, unlike the proposal's full-loan, variable-principal budget model.
- No fresh validation of the archived training or optimisation was performed in this development session.

The source package also contains aggregate metrics, a presentation and loan-level predictions. Those are retained in the original package, not imported as final-study results. No borrower-level prediction file is committed here.

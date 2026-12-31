# Project development instructions

## Working agreement

This repository is the continuing source of truth for the project's development. Read README.md, docs/DEVELOPMENT.md, docs/METHODOLOGY.md, and docs/DECISIONS.md before making changes. Inspect the current branch and existing work before editing.

Maintain code, configuration, documentation, and meaningful validation together. End each development session by recording completed work, checks actually run, remaining blockers, and the next concrete step in docs/DEVELOPMENT.md. Record material scope or methodological changes in docs/DECISIONS.md.

## Research requirements

- Compare Logistic Regression, Decision Tree, Random Forest, and XGBoost on consistent eligible records and evaluation splits.
- Distinguish charge-off labels from a general or regulatory definition of default.
- Prevent leakage from repayment, recoveries, collections, and other post-decision information.
- Fit preprocessing and resampling only on training data.
- Select models and thresholds using validation data; reserve test data for final evaluation.
- The recorded forecast test was unsuccessful. Do not present forecasts as validated. New methods need a specification fixed before they run.
- Treat LendingClub results as international research evidence; do not claim Ghana validation.
- Never invent results, citations, data inspection, completed training, or business performance.
- Keep research references verifiable and reconcile in-text citations with APA 7 references when updating academic documents.

## Engineering requirements

Use small reusable modules, explicit configuration, deterministic seeds where supported, and recorded dependencies. Keep notebooks lightweight. Tests should cover consequential behaviour, including leakage prevention and portfolio constraint feasibility.

Never commit credentials, borrower-level records, full datasets, or large model binaries. Store reproducible acquisition instructions, checksums, and artifact locations instead. Review notebook outputs for sensitive data.

Do not overwrite unrelated work or rewrite branch history. Keep documentation clear about planned, implemented, and validated functionality.

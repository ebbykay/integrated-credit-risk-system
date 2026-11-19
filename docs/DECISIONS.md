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

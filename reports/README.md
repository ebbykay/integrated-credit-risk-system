# Reports

Aggregate results only. Keep borrower-level predictions and large artifacts outside Git.

| File | Contents | Produced by |
|---|---|---|
| [full_file_audit_2026_11_21.json](full_file_audit_2026_11_21.json) | Source audit, explained in [DATA_AUDIT.md](DATA_AUDIT.md) | `credit_risk audit` |
| [cohort_features.json](cohort_features.json) | Predictors and missing counts | `credit_risk.cohort` |
| [baseline_validation.json](baseline_validation.json) | First two baselines on validation loans | `credit_risk.baselines` |
| [four_model_comparison.json](four_model_comparison.json) | Validation and 2015 test metrics | `credit_risk.comparison` |
| [diagnostics_2015.json](diagnostics_2015.json) | Calibration bands and paired Brier interval | `credit_risk.diagnostics` |
| [monthly_portfolios_2015.json](monthly_portfolios_2015.json) | Nine policies across twelve months | `credit_risk.portfolio` |
| [model_decisions.json](model_decisions.json) | Predictor importance and allocations by classifier | `credit_risk.model_decisions` |
| [selection_risk_2015.json](selection_risk_2015.json) | Predicted and observed risk among selected loans | `credit_risk.selection` |
| [credit_risk_engine.json](credit_risk_engine.json) | Loss distribution, stress tests and risk grades | `credit_risk.risk` |

Each new result must identify the data fingerprint, configuration and code commit.

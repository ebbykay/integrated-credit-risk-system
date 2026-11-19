# Integrated Credit Risk System

Development of an Integrated Credit Risk Prediction and Loan Portfolio Optimisation System Using Machine Learning and Time Series Analysis.

Research prototype by Ebenezer Kwakye. This repository is the working home for project development: code, methodology, decisions, reproducible experiments, documentation, and development progress.

## Current status

Development foundation established. No data audit, trained models, validated performance results, optimisation implementation, or working application is included yet. Time-series forecasting remains conditional on evidence of historically valid data.

## Intended workflow

1. Audit the full LendingClub accepted-loan dataset and document eligibility and limitations.
2. Compare Logistic Regression, Decision Tree, Random Forest, and XGBoost for charge-off risk prediction.
3. Use calibrated probabilities in constrained loan selection and allocation.
4. Add forecasting only if historical outcomes and exposure can be reconstructed without future information.
5. Integrate validated components into an explainable decision-support prototype.

LendingClub is international research data. Results must not be presented as validated for Ghanaian microfinance institutions without local evaluation.

## Start here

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
| app/ | Decision-support interface once core components are validated |
| docs/ | Requirements, methodology, decisions, progress, and research sources |
| data/ | Data instructions and manifests; large datasets stored externally |

These implementation directories will be added with working components. Installation and execution commands will be documented when runnable code is available.

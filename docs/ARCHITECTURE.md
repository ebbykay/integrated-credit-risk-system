# Architecture

```mermaid
flowchart TD
    S[Private source file] --> A[audit: fingerprint and counts]
    A --> C[cohort: 16 origination features]
    C --> M[comparison: four classifiers and calibration]
    M --> P[portfolio: monthly loan selection]
    S --> P
    S --> O[outcomes: loss severity and default timing]
    P --> B[backtest and rate_experiment]
    P --> R[selection and risk: loss distribution, stress, grades]
    O --> V[vintage and forecast: default index and rolling tests]
    M --> D[Offline dashboard and planner]
    R --> D
    D --> W[Local workspace: accounts, review, audit history]
    W --> H[Human reviewer]
```

Research code is in `src/credit_risk`, the application in `app`, and aggregate evidence in `reports`. Loan records and the fitted model stay outside Git.

## Boundaries

- **Prediction and outcome.** Only `cohort.py` defines model inputs. Payment, recovery and date fields are read by the evaluation modules alone.
- **Research and application.** The dashboard reads committed reports and an exported copy of the model. It cannot change either.
- **Estimate and decision.** Scores and allocations cannot approve a loan. A reviewer records each decision.
- **Provenance.** Each step checks the fingerprint of its inputs and stops on a mismatch.

## Technology choices

The current stack meets present needs. Each proposed tool has a trigger that would justify adding it.

| Area | Now | Proposed | Decision |
|---|---|---|---|
| Data processing | csv and pandas | Polars, DuckDB, PyArrow | Keep. One file, read in a few minutes. Reconsider for several sources or repeated queries |
| Models | scikit-learn, XGBoost | Same | Keep |
| Optimisation | SciPy with HiGHS | Pyomo, OR-Tools | Keep. HiGHS solves 1,000 loans within its 0.01% tolerance. Pyomo helps once there are many constraint types |
| Survival and forecasting | NumPy | Lifelines, Statsmodels | Add Lifelines for the survival model. The forecasts did not justify a larger library |
| Explanations | Permutation importance | SHAP | Add with per-loan explanations |
| Experiment and data tracking | Fingerprints and committed reports | MLflow, DVC | Keep. Reconsider when models are retrained regularly |
| Backend | FastAPI, loopback only | FastAPI | Keep |
| Database | SQLite | PostgreSQL | Change for several simultaneous institutions or servers |
| Frontend | One offline HTML page | React, Next.js | Keep for research. Rebuild with a pilot institution's requirements |
| Deployment and monitoring | None | Docker, OpenTelemetry, Evidently | Add with a hosted pilot |
| Tests | unittest, Chromium checks by hand | Pytest, Playwright | Pytest already runs these tests. Automate the browser checks when the interface stabilises |

## Future services

The API should wrap the existing modules without changing them: score an application, propose an allocation, and report portfolio risk. An assistant would call that API with read-only access. Any action it proposes would go through the existing human review.

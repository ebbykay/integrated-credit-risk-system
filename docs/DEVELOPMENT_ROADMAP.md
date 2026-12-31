# Development roadmap

Scientific validity comes before features. A polished interface on unreliable risk estimates would mislead more people. Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Now: a trustworthy baseline

| # | Task | Depends on | Done when |
|---|---|---|---|
| 1 | Run the [Colab notebook](../notebooks/run_private_checks.ipynb) | Project owner | Five result files and `status.json` saved, each step marked done |
| 2 | Report the interest rate experiment under its fixed rule | 1 | Chapter Four updated whichever way it falls |
| 3 | Replace the 60% loss and full-repayment assumptions with measured rates | 1, approval | 2015 rerun labelled as a follow-up |
| 4 | Apply the time series gates | 1 | Pass or fail recorded, title settled with the supervisor |
| 5 | Confirm licence, official data dictionary and snapshot date | Project owner | Recorded in the data dictionary |
| 6 | Reconcile the proposal and chapters with the implemented methods | Current documents | No conflicting claims |

## Next: better decisions

| # | Task | Depends on |
|---|---|---|
| 7 | Correct selection risk: a price-aware model, an adjustment from earlier portfolios, or robust optimisation | 2 |
| 8 | Forecast first missed payments, only if the gates pass | 4 |
| 9 | Survival model of default timing, giving monthly rather than whole-term risk | 4 |
| 10 | Concentration limits by purpose and state, and a risk-return frontier | 3 |
| 11 | Per-loan explanations and drift monitoring | 7 |

## Later: product

| # | Task | Condition |
|---|---|---|
| 12 | Scoring and optimisation API separated from the browser | 7 complete |
| 13 | Role-based institutional deployment, PostgreSQL, monitoring | A named pilot institution and security review |
| 14 | Local model for Ghana | A lender's data, with permission |
| 15 | Language-model assistant, then agents that propose actions for human approval | 7 and 11 complete |

## Versions

| Version | Meaning | Position |
|---|---|---|
| 1.0 | Predictive credit risk model | Complete for research use |
| 2.0 | Integrated risk and optimisation | Built, blocked by items 1 to 3 |
| 3.0 to 6.0 | Decision platform, assistant, agents, enterprise | Not started. They need a validated 2.0 and outside partners |

Practitioner review can start at any time and does not depend on this list.

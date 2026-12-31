# Development roadmap

Scientific validity comes before features. A polished interface on unreliable risk estimates would mislead more people. Current state: [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Done

The real-data run on 30 December settled the interest rate experiment, loss measurement, backtest and time series gates. A second run tested the measured rates, which made the optimiser's result worse. A third tested a correction for selected loans, which closed the 2015 gap. [Results](CHAPTER_FOUR.md)

## Now: decisions the results require

| # | Task | Depends on | Done when |
|---|---|---|---|
| 1 | Confirm the correction on other loans. 2015 loans outside the sampled pools are available, but they were part of the model's test scores | Approval | Reported under the existing rule |
| 2 | Build a version that uses only outcomes known at each date, with the survival model in item 6 | 6 | Compared with the version that uses final outcomes |
| 3 | Agree with the supervisor how the title treats the negative forecasting result | Project owner | Recorded in DECISIONS.md |
| 4 | Confirm licence, official data dictionary and snapshot date | Project owner | Recorded in the data dictionary |
| 5 | Reconcile the proposal and other chapters with these results | Current documents | No conflicting claims |

## Next: better decisions

| # | Task | Depends on |
|---|---|---|
| 6 | Survival model of default and early repayment, giving expected cash flow by month | Default dates, now measured |
| 7 | Robust optimisation. Low priority, since corrected probabilities made the optimiser and simple rankings equal | 2 |
| 8 | Concentration limits by purpose and state, and a risk-return frontier | 1 |
| 9 | Test the six-month average forecast on data not yet used | New data |
| 10 | Test on untouched loans, such as 2016 or 60-month loans | Owner's choice of data |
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
| 2.0 | Integrated risk and optimisation | Built and tested. Needs items 1, 2 and 7 |
| 3.0 to 6.0 | Decision platform, assistant, agents, enterprise | Not started. They need a validated 2.0 and outside partners |

Practitioner review can start at any time and does not depend on this list.

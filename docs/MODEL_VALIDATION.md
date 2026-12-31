# Model validation

All figures come from [four_model_comparison.json](../reports/four_model_comparison.json), [selection_risk_2015.json](../reports/selection_risk_2015.json) and [diagnostics_2015.json](../reports/diagnostics_2015.json).

## Design

| Partition | Issued | Loans | Use |
|---|---|---:|---|
| Development | 2012–2013 | 143,892 | Fit, with two expanding time folds for settings |
| Calibration | Jan–Jun 2014 | 71,955 | Fit probability adjustments |
| Validation | Jul–Dec 2014 | 90,615 | Choose model, adjustment and threshold |
| Test | 2015 | 282,787 | Final evaluation of locked choices |

All four classifiers use the same loans, features and selection measure (Brier score).

## Results on 2015 loans

| Model | ROC-AUC | PR-AUC | Brier | Gini | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.654 | 0.230 | 0.1223 | 0.307 | 0.219 | 0.588 | 0.319 | 62.6% |
| Decision Tree | 0.621 | 0.201 | 0.1241 | 0.241 | 0.212 | 0.476 | 0.293 | 65.9% |
| Random Forest | 0.657 | 0.235 | 0.1221 | 0.315 | 0.219 | 0.587 | 0.319 | 62.7% |
| XGBoost | 0.659 | 0.239 | 0.1220 | 0.318 | 0.219 | 0.596 | 0.321 | 62.4% |

A constant 12.7% prediction scores a Brier of 0.1272. Calling every loan repaid is 85.1% accurate, more than any classifier at its F1 threshold. Accuracy is therefore a poor guide here.

## Assessment

| Question | Finding |
|---|---|
| Does it rank risk? | Yes, modestly |
| Is the winner clear? | Barely. XGBoost beats Random Forest by 0.00009 in Brier score (95% interval 0.00002 to 0.00017) |
| Are probabilities reliable overall? | They run low in 2015: 13.0% against 14.9% |
| Are they reliable for selected loans? | **No**: 11.8% against 18.8% |
| Is it interpretable? | Logistic Regression is close in accuracy and easier to explain. That trade-off deserves discussion with practitioners |
| Is it stable over time? | One test year only |
| Is it fair? | Untested. The source lacks protected attributes |

## What this does not show

This is a retrospective comparison and not a simulated deployment. By December 2014 only 32% of development outcomes and 9% of calibration outcomes were known, assuming a five-month reporting delay. [Outcomes](../reports/loan_outcomes.json) The 2015 outcomes have now been studied closely, so any improved model needs fresh data for an untouched test.

## Costs of errors

The F1 threshold is a classification summary and carries no financial meaning. The optimiser uses probabilities directly, so no approval threshold is applied. The [backtest](../reports/backtest.json) measures realised cost: the base portfolio lost USD 0.27 million against an estimated gain of 2.16 million.

## Adding the interest rate

The fixed rule on 2014 loans supported a model that includes the contractual rate. In 2015 it ranked better (ROC-AUC 0.684) and halved the selection gap, but understated average risk more (11.7% against 14.9%). It has not been adopted. [Experiment](../reports/rate_experiment.json) Adding a shift learned from the previous six months of selected loans closed the 2015 gap. [Correction](../reports/correction.json)

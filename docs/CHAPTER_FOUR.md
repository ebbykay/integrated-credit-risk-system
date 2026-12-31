# Chapter Four — Results and discussion

## 4.1 Study population and evaluation design

This study examined whether estimated charge-off probabilities could guide the selection of whole loans under capital and risk constraints. The full LendingClub file contained 2,260,668 loan records and 33 summary or section rows. Among 589,635 loans issued from 2012 to 2015 with a 36-month term, 589,488 had an exact final status of Fully Paid or Charged Off. Restricting the analysis to individual applications removed a further 239 loans, leaving 589,249. Each observation represents one accepted loan.

The models used 16 predictors. Loan amount, debt-to-income ratio and credit history were available as candidate origination characteristics. Repayment and recovery information was excluded. The cohort included 143,892 development loans from 2012–2013, 71,955 calibration loans from January–June 2014, 90,615 validation loans from July–December 2014 and 282,787 test loans from 2015. The reported experiments establish comparative predictive performance.  [Data audit](../reports/DATA_AUDIT.md)

## 4.2 Classification performance

The model selection criterion was the validation Brier score, the average squared difference between a predicted probability and the recorded outcome (1 for Charged Off, 0 for Fully Paid). Smaller values indicate more accurate probabilities. This criterion reflects how the portfolio model uses the probability itself to calculate expected loss.

| Model | Validation Brier | Test Brier | Test ROC-AUC | Test average precision | Test recall |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.11715 | 0.12234 | 0.6535 | 0.2296 | 58.8% |
| Decision Tree | 0.11870 | 0.12407 | 0.6207 | 0.2011 | 47.6% |
| Random Forest | 0.11694 | 0.12214 | 0.6573 | 0.2354 | 58.7% |
| XGBoost | 0.11687 | 0.12204 | 0.6589 | 0.2389 | 59.6% |

XGBoost had the lowest validation Brier score. On the test cohort, it also gave the strongest ranking of the four models, although its ROC-AUC of 0.659 shows substantial overlap between the scores of fully paid and charged-off loans. At the threshold chosen on validation to maximise F1, XGBoost flagged 25,095 of 42,089 eventual charge-offs and also flagged 89,321 loans that were fully paid. Its precision was 21.9%. This trade-off matters if an institution plans to refer flagged cases for review. The portfolio experiment used the continuous probabilities.

A constant prediction equal to the development charge-off share (12.70%) gives a test Brier score of 0.12716. XGBoost reduced this by 4.0%, Random Forest by 3.9%, Logistic Regression by 3.8% and Decision Tree by 2.4%. The predictors therefore add information, but the gain is modest. XGBoost's Gini coefficient was 0.318. Its accuracy at the F1 threshold was 62.4%, below the 85.1% obtained by labelling every loan as repaid. Accuracy rewards ignoring the minority class, so it was not used to compare models. [Classification results](../reports/four_model_comparison.json)

### Which inputs carried predictive information?

On a fixed random sample of 10,000 validation loans, each predictor was shuffled five times while the remaining inputs and fitted model were held fixed. The table ranks predictors by the mean increase in Brier score after shuffling. A larger increase means predictions became less accurate when the original values were disrupted.

| Classifier | Largest increase | Second | Third |
|---|---|---|---|
| Logistic Regression | Origination FICO midpoint (0.00301) | Recent credit enquiries (0.00121) | Annual income (0.00110) |
| Decision Tree | Origination FICO midpoint (0.00241) | Annual income (0.00129) | Debt-to-income ratio (0.00055) |
| Random Forest | Origination FICO midpoint (0.00244) | Annual income (0.00128) | Debt-to-income ratio (0.00103) |
| XGBoost | Origination FICO midpoint (0.00316) | Annual income (0.00199) | Loan amount (0.00167) |

These rankings measure each fitted model’s reliance on a field in this sample. Correlated fields can share information, and the test does not establish the direction or causal effect of a predictor. [Feature results](../reports/model_decisions.json)

## 4.3 Reliability of the selected probabilities

Across the test cohort, XGBoost predicted a mean charge-off probability of 13.03%. The observed share was 14.88%, a gap of 1.85 percentage points. In the 20–25% predicted-risk band, the 27,862 loans had an average prediction of 22.14% and an observed charge-off share of 25.26%. Underprediction of this size can affect a funding decision because expected loss increases with the estimated probability of charge-off.

The test Brier difference for XGBoost minus Random Forest was −0.000094. A paired bootstrap that resampled the twelve issue months 10,000 times gave a 95% interval of −0.000166 to −0.000018. The interval favours XGBoost within this cohort, but the absolute improvement is small. The calculation holds the fitted models fixed and treats the months as exchangeable. It gives limited evidence about performance in other lending periods. [Calibration and uncertainty results](../reports/diagnostics_2015.json)

## 4.4 Changes across origination cohorts

| Year of issue | Eligible loans | Eventually charged off | Share |
|---|---:|---:|---:|
| 2012 | 43,470 | 5,903 | 13.58% |
| 2013 | 100,422 | 12,378 | 12.33% |
| 2014 | 162,570 | 22,315 | 13.73% |
| 2015 | 282,787 | 42,089 | 14.88% |

The share fell in 2013 and rose in both subsequent cohorts. These figures group loans by the month or year they were issued and look ahead to their eventual outcomes. A lender forecasting in January 2015, for example, would have needed to know which earlier outcomes were already observable on that date.

### Could earlier outcomes have been known in time?

The source has no default date. The month after the last recorded payment was used instead. For 90.5% of charged-off loans, that month agreed within two months with the number of instalments paid. The required level, fixed beforehand, was 90%. The 2015 loans alone reached 89.7%, so the dates are usable but approximate.

With these dates, and assuming charge-offs became known five months after the last payment, only 32% of the 2012–2013 development loans had a known outcome by December 2014. For the calibration loans the share was 9%. A lender could therefore not have trained this model in time to use it in 2015. The test measures how well the relationships carry over to later loans. It does not simulate a lender working at that date. [Outcome timing](../reports/loan_outcomes.json)

### Forecasting missed payments

The dated records gave 103 usable months, enough to test forecasts. The target was the share of loans that first missed a payment three months ahead. The specification was recorded before any forecast was produced. It compared one model with two baselines over 61 monthly forecasts, from June 2013 to June 2018.

| Method | Mean absolute error (percentage points) |
|---|---:|
| Last known monthly rate | 0.113 |
| Default rates by loan age | 0.078 |
| Loan age and autoregression (the candidate) | 0.107 |

The mean observed rate was 0.597%. The candidate was less accurate than loan age alone by 0.029 points (95% interval 0.020 to 0.038), and its small gain over the last known rate was uncertain (−0.027 to 0.019). **Forecasting therefore failed its test.** The candidate also lost to loan age alone at one and six months ahead and with reporting delays of four and six months. All methods predicted too few missed payments, partly because later cohorts performed worse than earlier ones.

A simple six-month average of recent conditions had a lower error, 0.061 points. It was included for information and was not the method under test, so this suggests a question for new data and does not count as a success. The test was also strict and could miss a real pattern. [Forecast results](../reports/forecast.json) and [specification](DECISIONS.md)

## 4.5 Portfolio selection and sensitivity

The portfolio experiment drew 1,000 eligible loans per month from the 2015 cohort, giving 12,000 candidates. The optimiser could fund each loan in full or leave it unselected. Each month's base capital budget was 25% of candidate principal. Expected loss was limited to 10% of that budget, with a 60% loss of principal assumed on charge-off and a funding and servicing cost of 10% of principal over the term. Each alternative changed one assumption on the same candidate pools.

| Setting | Loans selected | Capital used (USD) | Expected loss (USD) | Expected net value (USD) |
|---|---:|---:|---:|---:|
| Base | 2,934 | 38,676,625 | 2,749,157 | 2,158,215 |
| Capital budget 10% | 1,145 | 15,470,700 | 1,064,712 | 1,306,208 |
| Capital budget 50% | 4,690 | 60,720,100 | 4,325,431 | 2,396,532 |
| Loss limit 5% | 2,329 | 31,312,175 | 1,933,803 | 1,904,486 |
| Loss limit 15% | 2,934 | 38,676,625 | 2,749,157 | 2,158,215 |
| Adverse loss rate 40% | 3,004 | 38,677,025 | 2,016,357 | 3,117,460 |
| Adverse loss rate 100% | 1,604 | 21,788,325 | 2,104,626 | 698,021 |
| Term cost 0% | 2,909 | 38,677,650 | 2,596,884 | 5,580,300 |
| Term cost 20% | 400 | 5,402,750 | 386,845 | 133,208 |

The 108 monthly solutions satisfied their respective constraints as measured by the predicted probabilities. Across the 12 base portfolios, the optimiser selected 2,934 loans and used about USD 38.68 million. Its expected net value of USD 2,158,215 exceeded the highest-expected-value ranking (USD 2,076,096) by USD 82,119, or about 4.0%. The lowest-risk ranking produced USD 1,582,062 and the random benchmark averaged USD 1,523,909. All comparisons used the same candidate pools, assumptions and limits. Whole-loan selection matters because the individually most attractive loans can leave part of the available budget difficult to allocate.

Tightening the loss limit from 10% to 5% of budget reduced the selected count from 2,934 to 2,329 and reduced expected loss by about USD 815,354. Raising the limit to 15% yielded the same base totals. The 10% limit did not bind in any month, so capital alone determined the base selection. Relaxing the limit provided no additional estimated value. The cost assumption also had a large effect. At 20% term cost, only 400 loans were selected.

Of the 2,934 loans selected under the base assumptions, 551 eventually charged off (18.78%). This is a count of observed outcomes. Dollar losses depend on principal, repayments and recoveries. The USD 2.16 million figure is an expected value under simplified contractual cash-flow assumptions. The next subsections compare it with what happened. [Monthly portfolio results](../reports/monthly_portfolios_2015.json)

### Did the selected loans carry the predicted risk?

The optimiser's estimates depend on the probabilities being reliable for the loans it selects. Reliability across the whole cohort does not guarantee this. The table compares predicted and observed charge-off rates among funded loans.

| Setting | Predicted | Observed | Gap (percentage points) | 95% interval |
|---|---:|---:|---:|---:|
| All 2015 test loans | 13.03% | 14.88% | 1.8 | – |
| Base | 11.85% | 18.78% | 6.9 | 5.7 to 8.1 |
| Capital budget 10% | 11.47% | 21.57% | 10.1 | 7.9 to 12.1 |
| Capital budget 50% | 11.87% | 17.40% | 5.5 | 4.8 to 6.3 |
| Loss limit 5% | 10.29% | 17.65% | 7.4 | 5.8 to 8.8 |
| Term cost 20% | 11.93% | 28.50% | 16.6 | 13.8 to 18.9 |

The selected loans were predicted to be safer than the average candidate and turned out to be riskier. The gap among them was almost four times the gap across the cohort. It appeared under all nine settings and for all four classifiers, with base-policy gaps between 6.9 points for XGBoost and 10.0 points for Decision Tree. The intervals resample the twelve issue months and share the limitations described in Section 4.3.

The financial consequence is substantial. If everything else had gone as assumed, the observed charge-offs would have cut the base portfolio's net value from USD 2.16 million to approximately USD 0.16 million. The Decision Tree portfolio had the largest estimated value in the classifier comparison below, and would have fallen to approximately −USD 0.45 million. Payment records later showed that the other assumptions were also inaccurate, as described under “What the selected loans returned”.

Two mechanisms may contribute. First, selecting the highest estimates favours loans whose risk happens to be underestimated, an effect Smith and Winkler (2006) call the optimizer's curse. Second, the classifiers exclude the interest rate, while the objective rewards larger instalments. If the lender charged more for risks that the 16 predictors do not capture, the optimiser would favour those loans. The large gap at a 20% term cost, where only the highest-yielding loans remain profitable, is consistent with this. The interest rate experiment below tests the second explanation.

Chance is a very unlikely explanation. A simulation drew 20,000 outcomes for the base portfolio using the predicted probabilities. Loans shared a common factor whose correlation, 0.0015, was estimated from the 36 issue months of 2012–2014. None of the simulated portfolios reached the 551 charge-offs observed. With the much higher correlation of 0.032 given by the Basel formula for other retail lending, about 4% did. The simulation treats loans selected in the same month as alike, and 2012–2014 included no severe downturn. [Simulation results](../reports/credit_risk_engine.json)

Predicted rates in the table weight loans by principal and observed rates weight loans equally, because the stored reports contain only these totals. The adjusted dollar figures treat loans within a portfolio as alike. With loan-level data and equal weighting by principal, the base gap is 6.6 points (11.8% against 18.5%). [Selection results](../reports/selection_risk_2015.json)

### Does the interest rate explain the gap?

The payment records support the second explanation. Sampled 2015 loans were split into five bands by promised payments per dollar borrowed. In the cheapest band the model predicted 7.7% charge-offs and 5.1% occurred. In the most expensive band it predicted 18.3% and 27.0% occurred. LendingClub's prices contained risk information that the 16 predictors lacked.

An experiment added the contractual interest rate to the XGBoost model. The decision rule was fixed beforehand and used only July–December 2014 loans. It supported the rate model. The Brier score fell by 0.00133 (95% interval 0.00112 to 0.00153), and the gap among selected loans fell from 7.5 to 4.5 points (reduction of 1.8 to 4.2). The table shows the 2015 follow-up, with rates weighted by principal.

| Probabilities used | Loans selected | Predicted | Observed | Gap (points) | Realised net value (USD) |
|---|---:|---:|---:|---:|---:|
| Published model | 2,934 | 11.8% | 18.5% | 6.6 | −267,418 |
| With the interest rate | 2,785 | 11.9% | 15.4% | 3.6 | −6,940 |
| Interest rate alone | 3,222 | 16.6% | 23.1% | 6.6 | −681,484 |
| Published, scaled up using 2014 | 1,325 | 14.7% | 16.5% | 1.8 | −117,158 |

Adding the rate roughly halved the gap but did not close it. The improvement in realised value, USD 260,478, is uncertain (95% interval −13,568 to 539,445). The rate model also understated risk more across all 2015 loans, predicting 11.7% against 14.9% observed, although it ranked borrowers better (ROC-AUC 0.684 against 0.659). It is therefore promising but not ready to replace the published model. The 2015 outcomes had already been studied, so these figures are a follow-up and not a fresh test. [Experiment results](../reports/rate_experiment.json)

### What the selected loans returned

The payment records show what each loan paid back. The optimiser assumed that charged-off loans lose 60% of principal and that repaid loans make all 36 payments. Neither assumption held.

- Charged-off loans selected in 2015 lost **40%** of principal after all payments and recoveries. Across all earlier loans the figure was 36%.
- About 60% of repaid loans finished at least three months early. Repaid loans in the selected portfolio paid 95% of the contractual total, because early repayment ends the interest.

| Step for the base 2015 portfolio | USD |
|---|---:|
| Net value estimated by the optimiser | 2,158,215 |
| More charge-offs than predicted | −1,974,768 |
| Smaller loss on each charged-off loan | +1,427,423 |
| Interest lost to early repayment | −1,878,287 |
| **Realised net value** | **−267,418** |

The loss on charged-off loans was USD 2.86 million, close to the USD 2.75 million expected. This agreement is a coincidence. The model predicted too few charge-offs, and the assumption overstated the cost of each one. Actual losses stayed within the limit in every month.

| Realised net value (USD) | July–December 2014 | 2015 |
|---|---:|---:|
| Optimiser | 135,903 | −267,418 |
| Lowest risk first | 142,037 | −187,239 |
| Highest expected value first | 190,257 | −169,081 |

The optimiser had the highest estimated value but the lowest realised value of the three in both periods. All three rules spent about the same capital. The 2015 differences could be due to chance. Against lowest risk first, the optimiser's difference was USD −80,179 (95% interval −274,953 to 144,453). Against highest expected value first, it was USD −98,337 (−246,715 to 41,275). Optimising more precisely on unreliable estimates brought no demonstrated benefit here.

These values deduct an assumed cost of 10% of principal on repaid loans, whatever their actual length. Before that cost, the selected 2015 loans returned about USD 2.89 million more than was lent. The sign of the result therefore depends on the cost assumption. The figures ignore the timing of cash flows and the reinvestment of early repayments. [Backtest results](../reports/backtest.json)

### How the classifier changed funding decisions

Each classifier scored the same twelve monthly pools using its previously selected calibration method. The optimiser used identical budgets, loss limits, instalments and cost assumptions. Every model first reproduced its published test Brier score to within 0.00000001.

| Model | Loans funded | In common with XGBoost | Capital used (USD) | Estimated net value (USD) | Observed charge-offs among selected |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 2,967 | 2,423 | 38,674,275 | 2,219,023 | 571 (19.25%) |
| Decision Tree | 2,827 | 2,198 | 38,675,225 | 2,461,248 | 622 (22.00%) |
| Random Forest | 2,761 | 2,470 | 38,676,250 | 2,281,584 | 524 (18.98%) |
| XGBoost | 2,934 | 2,934 | 38,676,625 | 2,158,215 | 551 (18.78%) |

The expected values use each classifier’s own probability estimates. A larger estimate alone cannot identify the most profitable allocation. The overlap count directly measures agreement on which loans to fund. Observed charge-offs describe outcomes in the selected pools. Realised value was measured only for XGBoost. [Portfolio comparison](../reports/model_decisions.json)

### Would more accurate assumptions have helped?

A follow-up replaced the two inaccurate assumptions with rates measured on loans issued before 2015: a 35.9% loss on charge-off and 96.9% of contractual payments received. The model, loan pools, budget and other settings stayed the same. The plan was recorded before the run. It warned that lower loss rates would make risky loans more attractive.

| Base policy, 2015 | Original assumptions | Measured rates |
|---|---:|---:|
| Loans selected | 2,934 | 3,026 |
| Predicted charge-offs, by principal | 11.8% | 13.5% |
| Observed charge-offs, by principal | 18.5% | 20.8% |
| Estimated net value (USD) | 2,158,215 | 2,028,341 |
| Realised net value (USD) | −267,418 | −537,039 |
| Months with losses above the limit | 0 of 12 | 3 of 12 |

**The result was worse.** Realised net value fell by USD 269,621 (95% interval 23,273 to 483,052). The optimiser chose riskier loans, and the model still understated their risk. With measured rates it also returned USD 222,345 less than ranking by expected value (interval 124,346 to 319,679).

The original 60% loss assumption had acted as an accidental safety margin, partly offsetting the underestimated charge-offs. Correcting one error while leaving the other removed that protection. The probabilities of selected loans need to be corrected before the financial assumptions are updated. These figures are a follow-up on outcomes already studied. [Results](../reports/measured_rates.json)

### Correcting the risk of selected loans

The final follow-up corrected the probabilities in two steps. It added the interest rate to the model. It then shifted every estimate by the error seen among the loans the optimiser would have selected in the previous six months. January–June 2014 set the shift for July–December 2014, and July–December 2014 set it for 2015. The decision rules were recorded before the run and used 2014 loans only.

The correction passed its rule. On July–December 2014 loans it reduced the selection gap from 7.5 to 4.6 points (reduction of 1.8 to 4.1), and realised net value did not fall. The improvement came from the interest rate, because the shift was close to zero in that period. The table shows the 2015 follow-up with the original loss and repayment assumptions.

| Probabilities used, 2015 | Capital used (USD million) | Selection gap (points) | 95% interval | Realised net value (USD) | Return on capital |
|---|---:|---:|---:|---:|---:|
| Published model | 38.7 | 6.6 | 5.1 to 8.1 | −267,418 | −0.69% |
| Interest rate added | 38.7 | 3.6 | 2.1 to 5.0 | −6,940 | −0.02% |
| Shift only | 17.1 | 1.5 | −1.5 to 4.2 | −112,516 | −0.66% |
| **Both (the correction)** | 30.0 | −0.5 | −1.9 to 1.0 | 65,252 | 0.22% |

**With both parts, the gap was no longer distinguishable from zero.** Realised net value rose by USD 332,669 compared with the published model (95% interval 45,347 to 657,297). Neither part alone gave a clear gain in value.

Four limits apply:

1. **A lender could not have done this in January 2015.** The shift used the final outcomes of loans issued in late 2014. About 2% of those outcomes were known by the end of 2014.
2. **The result is close to break-even.** The gain was 0.22% of capital over the term, under the assumed 10% cost. The optimiser had estimated USD 497,870.
3. **The optimiser added nothing beyond the correction.** Fewer loans had a positive estimated value than the budget could fund. The optimiser and both simple rankings therefore produced the same result in every month. The benefit came from better probabilities and from declining more loans.
4. **The 2015 outcomes had already been studied.** The result needs confirmation on loans that have not been used.

The second rule tested the measured loss and repayment rates again, now with the correction. They failed. On 2014 loans they lowered realised net value by USD 74,396 (95% interval 21,282 to 134,871). The original assumptions were therefore kept. [Results](../reports/correction.json) and [rules](DECISIONS.md)

## 4.6 Implications and scope

The prototype demonstrates that a lender can use estimated probabilities to compare funding choices under explicit constraints. The strongest classification model improved only slightly on Random Forest. The probabilities were reasonably reliable across the cohort but not among the loans selected by the optimiser. The estimated net values should therefore not be read as achievable returns. The portfolio expected to gain USD 2.16 million lost USD 0.27 million under the study's cost assumption. Including the lender's own price reduced the error by about half. Early repayment mattered almost as much as default. Using measured loss and repayment rates made the result worse. Correcting the probabilities with the interest rate and recent experience closed the gap in a 2015 follow-up, but relied on outcomes a lender would not yet have known. A lender would need to check calibration on selected loans, and model early repayment, before using such a system. The more consequential decision was how the allocation changed as the assumed cost or loss limit changed. Across the four classifiers, the share of selected loans that eventually charged off ranged from 18.78% for XGBoost to 22.00% for Decision Tree. These descriptive differences apply to the historical pools.

All empirical results concern resolved, accepted US consumer loans. The exclusion of rejected and unresolved loans limits generalisation. Chronological testing measures differences across origination cohorts. Most training outcomes were not yet known when the 2015 loans were issued. Applying the system in Ghana would require local borrower data, calibration and institutional validation.

## Reference

Smith, J. E., & Winkler, R. L. (2006). The optimizer's curse: Skepticism and postdecision surprise in decision analysis. *Management Science*, *52*(3), 311–322. https://doi.org/10.1287/mnsc.1050.0451

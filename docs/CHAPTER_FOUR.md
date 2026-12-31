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

The share fell in 2013 and rose in both subsequent cohorts. These figures group loans by the month or year they were issued and look ahead to their eventual outcomes. A lender forecasting in January 2015, for example, would have needed to know which earlier outcomes were already observable on that date. The data audit could not establish that timing. The study therefore reports descriptive cohort analysis. Historical forecasting remains conditional on a dated performance history. [Forecasting decision](DECISIONS.md)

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

Of the 2,934 loans selected under the base assumptions, 551 eventually charged off (18.78%). This is a count of observed outcomes. Dollar losses depend on principal, repayments and recoveries. The USD 2.16 million figure is an expected value under simplified contractual cash-flow assumptions; realised profit was not measured. The next subsection compares those outcomes with the predictions. [Monthly portfolio results](../reports/monthly_portfolios_2015.json)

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

The financial consequence is substantial. Applying the observed rate to the base portfolio with the same 60% loss assumption gives an estimated loss of USD 4.36 million. The model expected USD 2.75 million and the limit was USD 3.87 million. Estimated net value falls from USD 2.16 million to approximately USD 0.16 million, close to the break-even charge-off rate of about 19.4%. The Decision Tree portfolio had the largest estimated value in the classifier comparison below, and falls to approximately −USD 0.45 million.

Two mechanisms may contribute. First, selecting the highest estimates favours loans whose risk happens to be underestimated, an effect Smith and Winkler (2006) call the optimizer's curse. Second, the classifiers exclude the interest rate, while the objective rewards larger instalments. If the lender charged more for risks that the 16 predictors do not capture, the optimiser would favour those loans. The large gap at a 20% term cost, where only the highest-yielding loans remain profitable, is consistent with this. These explanations have not been tested on loan-level data.

Chance is a very unlikely explanation. A simulation drew 20,000 outcomes for the base portfolio using the predicted probabilities. Loans shared a common factor whose correlation, 0.0015, was estimated from the 36 issue months of 2012–2014. None of the simulated portfolios reached the 551 charge-offs observed. With the much higher correlation of 0.032 given by the Basel formula for other retail lending, about 4% did. The simulation treats loans selected in the same month as alike, and 2012–2014 included no severe downturn. [Simulation results](../reports/credit_risk_engine.json)

Predicted rates in the table weight loans by principal and observed rates weight loans equally, because the stored reports contain only these totals. The adjusted dollar figures treat loans within a portfolio as alike. They are approximations and do not measure realised profit. [Selection results](../reports/selection_risk_2015.json)

### How the classifier changed funding decisions

Each classifier scored the same twelve monthly pools using its previously selected calibration method. The optimiser used identical budgets, loss limits, instalments and cost assumptions. Every model first reproduced its published test Brier score to within 0.00000001.

| Model | Loans funded | In common with XGBoost | Capital used (USD) | Estimated net value (USD) | Observed charge-offs among selected |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 2,967 | 2,423 | 38,674,275 | 2,219,023 | 571 (19.25%) |
| Decision Tree | 2,827 | 2,198 | 38,675,225 | 2,461,248 | 622 (22.00%) |
| Random Forest | 2,761 | 2,470 | 38,676,250 | 2,281,584 | 524 (18.98%) |
| XGBoost | 2,934 | 2,934 | 38,676,625 | 2,158,215 | 551 (18.78%) |

The expected values use each classifier’s own probability estimates. A larger estimate alone cannot identify the most profitable allocation. The overlap count directly measures agreement on which loans to fund. Observed charge-offs describe outcomes in the selected pools; realised net profit would require cash-flow and recovery data. [Portfolio comparison](../reports/model_decisions.json)

## 4.6 Implications and scope

The prototype demonstrates that a lender can use estimated probabilities to compare funding choices under explicit constraints. The strongest classification model improved only slightly on Random Forest. The probabilities were reasonably reliable across the cohort but not among the loans selected by the optimiser. The estimated net values should therefore not be read as achievable returns, and an expected-loss limit based on these probabilities did not control the loss implied by later outcomes. A lender would need to check calibration on selected loans before using such a system. The more consequential decision was how the allocation changed as the assumed cost or loss limit changed. Across the four classifiers, the share of selected loans that eventually charged off ranged from 18.78% for XGBoost to 22.00% for Decision Tree. These descriptive differences apply to the historical pools.

All empirical results concern resolved, accepted US consumer loans. The exclusion of rejected and unresolved loans limits generalisation. Chronological testing measures differences across origination cohorts, while historical availability of all training outcomes at deployment dates remains unverified. Applying the system in Ghana would require local borrower data, calibration and institutional validation.

## Reference

Smith, J. E., & Winkler, R. L. (2006). The optimizer's curse: Skepticism and postdecision surprise in decision analysis. *Management Science*, *52*(3), 311–322. https://doi.org/10.1287/mnsc.1050.0451

# Risk methodology

Code: `credit_risk.risk` (published totals) and `credit_risk.outcomes` (private file). Results: [credit_risk_engine.json](../reports/credit_risk_engine.json).

## Components

| Component | Definition here | Status |
|---|---|---|
| Probability of default (PD) | Calibrated chance of charge-off over the 36-month term, not one year | Estimated |
| Exposure at default (EAD) | Funded amount less principal repaid | Measured |
| Loss given default (LGD) | 1 − net recoveries ÷ EAD, undiscounted | Measured |
| Cash loss rate | 1 − all cash received ÷ funded amount, on charged-off loans | Measured at 36% to 39%. The optimiser still **assumes 60%** |
| Expected loss | PD × cash loss rate × principal | Estimated from an assumption |
| Unexpected loss | Standard deviation of simulated losses | Simulated |

EL = PD × LGD × EAD uses the balance outstanding at default. The optimiser uses principal at issue, so its 60% already combines exposure, recoveries and interest received. Multiplying it by an EAD would count the reduction twice.

## Measured losses

Charged-off loans, weighted by dollars. [Source](../reports/loan_outcomes.json)

| Issued | Loans | Exposure at default ÷ funded | Loss given default | Cash loss rate |
|---|---:|---:|---:|---:|
| 2012–2013 | 18,281 | 57.7% | 89.3% | 36.1% |
| Jan–Jun 2014 | 9,515 | 56.6% | 88.7% | 35.1% |
| Jul–Dec 2014 | 12,800 | 57.4% | 88.5% | 36.2% |
| 2015 | 42,089 | 58.5% | 89.3% | 38.9% |

Lenders recovered little once a loan defaulted, but borrowers had already repaid over 40% of principal, plus interest. Loans from 2015 may have had less time for recoveries before the file ended.

The sections below still use the 60% assumption, so they overstate the loss on each charge-off. They also ignore early repayment, which lowers income. Putting the measured rates into the optimiser made its result worse, because the 60% assumption partly offsets understated charge-offs. [Follow-up](../reports/measured_rates.json)

## Loss distribution

Loans share one common factor. Given that factor Z, a loan charges off with probability

Φ( (Φ⁻¹(PD) + √ρ Z) ÷ √(1−ρ) )

The correlation ρ is estimated from the 36 issue months of 2012–2014, by matching how often two loans from the same month both charge off. The estimate is 0.0015 (95% interval 0.0006 to 0.0024). For comparison, the [Basel "other retail" formula](https://cbben.thomsonreuters.com/entiresection/109034) gives 0.032 at this level of risk.

Base policy, 2,934 loans, USD 38.7 million, using the model's predicted risk:

| Assumption | Expected loss | Unexpected loss | 99% loss | 99.9% loss | Chance of 551 or more charge-offs |
|---|---:|---:|---:|---:|---:|
| Independent loans | 2.75 | 0.14 | 3.07 | 3.18 | None of 20,000 |
| Estimated correlation | 2.75 | 0.23 | 3.30 | 3.49 | None of 20,000 |
| Basel correlation | 2.75 | 0.85 | 5.09 | 6.13 | 4.2% |

Amounts in USD million.

**Is the shortfall bad luck?** Very unlikely. 551 selected loans charged off. With the estimated correlation, none of 20,000 simulated portfolios reached that number. At the higher Basel correlation about 4% did. The Basel formula expects a one-year default rate and is applied here to a 36-month rate, so it is only a rough comparison. The better explanation is that the model understated the risk of the loans the optimiser chose.

## Stress test

Expected net value of the base portfolio in USD million:

| Charge-off rate | 60% loss | 80% loss | 100% loss |
|---|---:|---:|---:|
| Predicted (11.8%) | 2.16 | 1.24 | 0.33 |
| Observed (18.8%) | 0.16 | −1.29 | −2.74 |
| Observed + 25% (23.5%) | −1.19 | −3.00 | −4.82 |
| Observed + 50% (28.2%) | −2.54 | −4.72 | −6.90 |

At the observed charge-off rate, the portfolio only just breaks even at a 60% loss rate, before allowing for early repayment. These are hypothetical shocks. They are not linked to economic forecasts.

## Risk grades

Grades use fixed probability bands. The score is 600 at ten repaid loans per charge-off and rises 20 points each time those odds double. It is a presentation of the same probability and adds no information.

| Grade | Probability | 2015 loans | Predicted | Observed | Score at mean |
|---|---:|---:|---:|---:|---:|
| A | 0–5% | 20,908 | 3.6% | 3.4% | 628 |
| B | 5–10% | 82,653 | 7.7% | 8.9% | 605 |
| C | 10–15% | 82,810 | 12.4% | 14.6% | 590 |
| D | 15–20% | 55,749 | 17.3% | 19.7% | 579 |
| E | 20–25% | 27,862 | 22.1% | 25.3% | 570 |
| F | 25–30% | 9,491 | 27.0% | 29.4% | 562 |
| G | 30–100% | 3,314 | 33.4% | 35.5% | 553 |

## Limits

- Loans within a month are treated as equal in size and risk, which narrows the distribution.
- 2012–2014 was a benign period, so the estimated correlation is a weak guide to a downturn.
- Losses are undiscounted, and loss severity does not worsen with the common factor.
- These are research measures. They are not regulatory capital, provisioning or IFRS 9 calculations.

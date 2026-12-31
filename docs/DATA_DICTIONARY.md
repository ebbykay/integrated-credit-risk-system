# Data dictionary

Source: LendingClub accepted loans, 2007 to 2018 Q4, 151 columns. [Audit](../reports/DATA_AUDIT.md)

The meanings below come from column names, checks in this repository and [third-party copies](https://figshare.com/articles/dataset/Lending_club_dataset_description/20016077) of LendingClub's dictionary. The official dictionary, licence and snapshot date are **unconfirmed**.

## Model inputs (known when the loan was issued)

| Feature | Meaning | Unit | Preparation |
|---|---|---|---|
| `loan_amnt` | Amount requested | USD | As recorded |
| `annual_inc` | Stated annual income | USD | As recorded |
| `dti` | Monthly debt payments over income | % | As recorded |
| `delinq_2yrs` | Payments 30 or more days late in two years | Count | As recorded |
| `inq_last_6mths` | Credit enquiries in six months | Count | As recorded |
| `pub_rec` | Adverse public records | Count | As recorded |
| `pub_rec_bankruptcies` | Bankruptcies on record | Count | As recorded |
| `open_acc` | Open credit lines | Count | As recorded |
| `total_acc` | All credit lines, open or closed | Count | As recorded |
| `revol_bal` | Revolving credit balance | USD | As recorded |
| `revol_util` | Revolving credit used | % | 300 missing or invalid |
| `purpose` | Stated reason for the loan | Category | As recorded |
| `emp_length` | Years in employment | Category | 35,289 missing |
| `home_ownership` | Rent, own, mortgage or other | Category | As recorded |
| `fico_midpoint` | Midpoint of the origination FICO range | Score | Derived from two fields |
| `credit_age_months` | Months since the first credit line | Months | Derived from two dates |

Negative or non-numeric values count as missing. Missing numbers take the median of the training loans. No outliers are removed or capped.

## Excluded from the model on purpose

| Field | Known at issue | Reason |
|---|---|---|
| `int_rate`, `grade`, `sub_grade` | Yes | Contain LendingClub's own risk assessment. The rate is tested in a separate experiment |
| `installment` | Yes | Depends on the rate. Used by the optimiser for income |
| Payments, recoveries, last payment, last FICO, hardship, settlement | **No** | Outcomes. Using them would leak the answer |

## Target

`charge_off` is 1 for `Charged Off` and 0 for `Fully Paid`. Unresolved loans are excluded: 147 of 589,635 in scope. Charge-off is an accounting event and differs from regulatory definitions of default.

## Outcome fields (evaluation only)

| Field | Use |
|---|---|
| `funded_amnt`, `total_rec_prncp` | Exposure at default |
| `recoveries`, `collection_recovery_fee` | Net recoveries |
| `total_pymnt`, `total_rec_int`, `total_rec_late_fee` | Cash received |
| `last_pymnt_d` | Stand-in for default timing. Agrees with instalments paid within two months for 90.5% of charge-offs |

## Population limits

36-month individual loans issued 2012 to 2015. Rejected applicants are absent, so results apply only to borrowers LendingClub accepted. Loan identifiers do not reveal repeat borrowers.

"""Synthetic lender with known cash flows, shared by the backtest and rate experiment."""
import csv
import gzip

import numpy as np
import pandas as pd

from credit_risk.cohort import FEATURES

BACKTEST_MONTHS = [(2014, m) for m in range(7, 13)] + [(2015, m) for m in range(1, 13)]
ALL_MONTHS = [(year, m) for year in range(2012, 2016) for m in range(1, 13)]
NAMES = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()


def synthetic_loans(per_month=150, months=BACKTEST_MONTHS, priced=True, seed=7):
    """The lender sees a risk signal that the approved features omit.

    With priced=True the signal moves the interest rate and instalment. Otherwise
    the price is random noise and the rate carries no information about risk.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year, month in months:
        for _ in range(per_month):
            fico = int(rng.integers(132, 160)) * 5
            hidden = rng.normal()
            risk = 1 / (1 + np.exp(-(-1.9 - (fico - 730) / 60 + .9 * hidden)))
            principal = int(rng.integers(20, 200)) * 100
            markup = risk if priced else rng.uniform(.02, .5)
            instalment = round(principal * (1.13 + .5 * markup) / 36, 2)
            charged = rng.random() < risk
            paid = round(principal * .3, 2) if charged else round(36 * instalment, 2)
            recovered = round(principal * .05, 2) if charged else 0
            last = year * 12 + month - 1 + (round(paid / instalment) if charged else 36)
            rows.append({
                'id': str(len(rows)), 'issue_d': f'{NAMES[month - 1]}-{year}', 'term': '36 months',
                'loan_status': 'Charged Off' if charged else 'Fully Paid', 'application_type': 'Individual',
                'loan_amnt': principal, 'funded_amnt': principal, 'installment': instalment, 'int_rate': round(5 + 40 * markup, 2),
                'annual_inc': 60000, 'dti': 15, 'delinq_2yrs': 0, 'inq_last_6mths': 0, 'pub_rec': 0,
                'pub_rec_bankruptcies': 0, 'open_acc': 8, 'total_acc': 20, 'revol_bal': 5000,
                'revol_util': 40, 'purpose': 'car', 'emp_length': '5 years', 'home_ownership': 'RENT',
                'fico_range_low': fico - 2, 'fico_range_high': fico + 2, 'earliest_cr_line': 'Jan-2000',
                'total_pymnt': round(paid + recovered, 2), 'total_rec_prncp': paid, 'total_rec_int': 0,
                'total_rec_late_fee': 0, 'recoveries': recovered,
                'collection_recovery_fee': round(recovered * .2, 2),
                'last_pymnt_d': f'{NAMES[last % 12]}-{last // 12}'})
    return rows


def write_source(path, rows):
    with gzip.open(path, 'wt', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=sorted(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def approved_features(rows):
    """Model inputs as the cohort export would derive them, except credit age."""
    return pd.DataFrame({**{f: [r.get(f) for r in rows] for f in FEATURES},
                         'fico_midpoint': [r['fico_range_low'] + 2 for r in rows],
                         'credit_age_months': 180})[list(FEATURES)]

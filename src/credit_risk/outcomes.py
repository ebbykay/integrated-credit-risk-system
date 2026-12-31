"""Measure exposure, loss severity, repayment and default timing on resolved loans.

Reads the private source and returns totals only. Every field used here became
known after a loan was issued, so none may enter the classifier.

For charged-off loans:
- exposure at default is the funded amount less principal repaid;
- loss given default is one less net recoveries over that exposure, undiscounted;
- the cash loss rate is one less all cash received over the funded amount. The
  optimiser's 60% assumption corresponds to this rate.

The source has no default date. The month of the last recorded payment stands in
for it and is checked against the number of instalments paid.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .audit import fingerprint, issue_month, partition

MONEY = ['loan_amnt', 'funded_amnt', 'installment', 'total_pymnt', 'total_rec_prncp', 'total_rec_int',
         'total_rec_late_fee', 'recoveries', 'collection_recovery_fee']
TEXT = ['issue_d', 'term', 'loan_status', 'application_type', 'last_pymnt_d']
TERM = 36
LAGS = (4, 5, 6)  # Months from last payment to charge-off. Published descriptions differ.
ORIGINS = ('2013-12', '2014-06', '2014-12')


def month_number(month):
    return int(month[:4]) * 12 + int(month[5:]) - 1


def source_month(value):
    month = issue_month(value.strip())
    return month_number(month) if month else np.nan


def month_name(number):
    return f'{int(number) // 12}-{int(number) % 12 + 1:02d}'


def read_loans(source, chunk=200_000):
    """All 36-month individual loans issued up to December 2015, in any status."""
    kept, end = [], month_number('2015-12')
    for part in pd.read_csv(source, usecols=MONEY + TEXT, dtype=str, chunksize=chunk):
        part = part[(part.term.str.strip() == f'{TERM} months') & (part.application_type == 'Individual')].copy()
        for name in ('issue_d', 'last_pymnt_d'):
            part[name] = part[name].map({v: source_month(v) for v in part[name].dropna().unique()})
        part = part[part.issue_d <= end]
        part[MONEY] = part[MONEY].apply(pd.to_numeric)
        kept.append(part)
    data = pd.concat(kept, ignore_index=True)
    data['partition'] = data.issue_d.map({m: partition(month_name(m)) for m in data.issue_d.unique()})
    data['charged'] = data.loan_status == 'Charged Off'
    data['resolved'] = data.loan_status.isin(['Charged Off', 'Fully Paid'])
    # A loan with no payment at all has no last payment month and stopped at age zero.
    age = data.last_pymnt_d - data.issue_d
    data['age'] = age.where(data.last_pymnt_d.notna(), np.where(data.total_pymnt == 0, 0, np.nan))
    data.loc[data.age < 0, 'age'] = np.nan
    return data


def quartiles(values):
    return np.nanquantile(values, [.25, .5, .75]).tolist() if len(values) else None


def severity(loans):
    """Loss components for charged-off loans, as ratios of totals."""
    x = loans[loans.charged]
    funded, exposure = x.funded_amnt, x.funded_amnt - x.total_rec_prncp
    recovered = x.recoveries - x.collection_recovery_fee
    cash = x.total_pymnt - x.collection_recovery_fee
    positive = exposure > 0
    return dict(loans=len(x), funded=float(funded.sum()),
                exposure_share=float(exposure.sum() / funded.sum()),
                loss_given_default=float(1 - recovered.sum() / exposure.sum()),
                principal_loss_rate=float((exposure - recovered).sum() / funded.sum()),
                cash_loss_rate=float((funded - cash).sum() / funded.sum()),
                loans_with_recovery=float((x.recoveries > 0).mean()),
                loan_level_quartiles=dict(
                    exposure_share=quartiles(exposure / funded),
                    loss_given_default=quartiles((1 - recovered / exposure)[positive]),
                    cash_loss_rate=quartiles(1 - cash / funded)),
                loans_without_exposure=int((~positive).sum()))


def repayment(loans):
    x = loans[~loans.charged]
    return dict(loans=len(x), share_of_contractual_payments=float(x.total_pymnt.sum() / (TERM * x.installment).sum()),
                mean_age_at_last_payment=float(x.age.mean()),
                repaid_three_or_more_months_early=float((x.age <= TERM - 3).mean()))


def timing(loans):
    """Compare elapsed months with instalments paid. Late recoveries would push dates out."""
    x = loans[loans.charged]
    gap = x.age - (x.total_rec_prncp + x.total_rec_int) / x.installment
    dated = gap.notna()
    return dict(charged_off=len(x), undated=int((~dated).sum()),
                agree_within_2_months=float((gap[dated].abs() <= 2).mean()),
                gap_quartiles=quartiles(gap[dated]), last_payment_after_term=float((x.age[dated] > TERM).mean()),
                median_age=float(x.age.median()))


def known_by(loans, origin, lag):
    """What a lender could have known at the end of one month, given a charge-off lag."""
    cutoff = month_number(origin)
    known = loans.issue_d + loans.age + np.where(loans.charged, lag, 0) <= cutoff
    return dict(loans=len(loans), outcome_known=float(known.mean()),
                charge_off_share_among_known=float(loans.charged[known].mean()) if known.any() else None,
                final_charge_off_share=float(loans.charged.mean()))


def triangle(loans):
    """Loans leaving each issue month by age at last payment. The input to vintage analysis."""
    rows = {}
    for issued, group in loans.groupby('issue_d'):
        dated = group[group.resolved & group.age.notna()]

        def counts(part):
            return np.bincount(part.age.astype(int)).tolist() if len(part) else []
        rows[month_name(issued)] = dict(
            loans=len(group), charged=counts(dated[dated.charged]), repaid=counts(dated[~dated.charged]),
            other_status=int((~group.resolved).sum()),
            undated=int((group.resolved & group.age.isna()).sum()))
    return rows


def measure(data):
    cohort = data[data.partition.notna() & data.resolved]
    parts = {name: group for name, group in cohort.groupby('partition')}
    split = {'development': '2013-12', 'calibration': '2014-06', 'validation': '2014-12'}
    return dict(
        severity={**{name: severity(g) for name, g in parts.items()},
                  'before_2015': severity(cohort[cohort.partition != 'test'])},
        repayment={**{name: repayment(g) for name, g in parts.items()},
                   'before_2015': repayment(cohort[cohort.partition != 'test'])},
        timing={name: timing(g) for name, g in parts.items()},
        known_outcomes={origin: {name: {str(lag): known_by(parts[name], origin, lag) for lag in LAGS}
                                 for name, end in split.items() if name in parts and end <= origin}
                        for origin in ORIGINS},
        triangle=triangle(data))


def run(source, reports):
    audit = json.loads((reports / 'full_file_audit_2026_11_21.json').read_text(encoding='utf-8'))
    if fingerprint(source) != audit['source']['sha256']:
        raise ValueError('Input fingerprint differs from audited source')
    data = read_loans(source)
    found = {name: group.loan_status.value_counts().to_dict()
             for name, group in data[data.resolved].groupby('partition')}
    if found != audit['partitions']:
        raise ValueError('Loan counts disagree with the audit')
    return dict(source_sha256=audit['source']['sha256'], **measure(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('source', type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.reports), indent=2, allow_nan=False))

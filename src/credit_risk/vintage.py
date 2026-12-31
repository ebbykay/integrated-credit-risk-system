"""Vintage curves, a calendar-month default index and the forecasting gates.

Reads the aggregate output of credit_risk.outcomes. The default month is the
month after the last recorded payment, when an instalment was first missed.

A raw monthly default rate mostly follows the age of the loan book. The index
divides observed defaults by those expected from each age's average rate, so
that it can show whether conditions changed. Averages use the whole history, so
the index is descriptive. A forecast must re-estimate them at each origin.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from .outcomes import month_name, month_number

# Fixed before any run on real loans. See "2026-12-29 time series gates" in docs/DECISIONS.md.
MIN_AGREEMENT = .9
MAX_UNDATED = .01
MIN_AT_RISK = 5000
MIN_MONTHS = 48  # 36 to fit and 12 to evaluate.
OBSERVATION_LAG = 6


def matrices(triangle):
    """At-risk and default counts by issue month and age."""
    months = sorted(triangle)
    width = max(len(row[k]) for row in triangle.values() for k in ('charged', 'repaid')) + 1
    default, at_risk = np.zeros((len(months), width)), np.zeros((len(months), width))
    for i, month in enumerate(months):
        row = triangle[month]
        charged, repaid = [np.pad(row[k], (0, width - len(row[k]))) for k in ('charged', 'repaid')]
        default[i, 1:] = charged[:-1]
        # Loans last paid at age a are present through age a+1 if charged off, or a if repaid.
        left = np.concatenate([[0], np.cumsum(repaid)[:-1]]) + np.concatenate([[0, 0], np.cumsum(charged)[:-2]])
        at_risk[i] = charged.sum() + repaid.sum() - left
    at_risk[:, 0] = 0  # No instalment is due in the issue month.
    return months, at_risk, default


def curves(triangle):
    """Cumulative share of each issue year's loans in default, by months since issue."""
    months, _, default = matrices(triangle)
    result = {}
    for year in sorted({m[:4] for m in months}):
        rows = [i for i, m in enumerate(months) if m[:4] == year]
        loans = sum(triangle[months[i]]['loans'] for i in rows)
        share = default[rows].sum(0).cumsum() / loans
        result[year] = dict(loans=loans, **{f'month_{a}': float(share[min(a, len(share) - 1)])
                                            for a in (6, 12, 18, 24, 30, 36)}, final=float(share[-1]))
    return result


def calendar(triangle):
    months, at_risk, default = matrices(triangle)
    exposure = at_risk.sum(0)
    rate = np.divide(default.sum(0), exposure, out=np.zeros(len(exposure)), where=exposure > 0)
    totals = {}
    for i, month in enumerate(months):
        for age in range(1, at_risk.shape[1]):
            if at_risk[i, age]:
                row = totals.setdefault(month_number(month) + age, [0, 0, 0])
                row[0] += at_risk[i, age]
                row[1] += default[i, age]
                row[2] += at_risk[i, age] * rate[age]
    return [dict(month=month_name(m), at_risk=int(r[0]), defaults=int(r[1]), expected=float(r[2]),
                 index=float(r[1] / r[2]) if r[2] else None) for m, r in sorted(totals.items())]


def gates(outcomes, series):
    charged = sum(t['charged_off'] for t in outcomes['timing'].values())
    agreement = sum(t['agree_within_2_months'] * (t['charged_off'] - t['undated'])
                    for t in outcomes['timing'].values()) / charged
    undated = sum(t['undated'] for t in outcomes['timing'].values()) / charged
    longest = run = 0
    for row in series:
        run = run + 1 if row['at_risk'] >= MIN_AT_RISK else 0
        longest = max(longest, run)
    checks = {
        'default_dates_agree_with_payments': dict(value=agreement, required=MIN_AGREEMENT,
                                                  passed=agreement >= MIN_AGREEMENT),
        'undated_charge_offs': dict(value=undated, allowed=MAX_UNDATED, passed=undated <= MAX_UNDATED),
        'usable_months_after_reporting_lag': dict(value=longest - OBSERVATION_LAG, required=MIN_MONTHS,
                                                  passed=longest - OBSERVATION_LAG >= MIN_MONTHS)}
    return dict(checks=checks, forecasting_feasible=all(c['passed'] for c in checks.values()))


def analyse(outcomes):
    series = calendar(outcomes['triangle'])
    return dict(source_sha256=outcomes['source_sha256'], curves=curves(outcomes['triangle']),
                calendar=series, gates=gates(outcomes, series))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('outcomes', type=Path, help='Output of credit_risk.outcomes')
    args = parser.parse_args()
    print(json.dumps(analyse(json.loads(args.outcomes.read_text())), indent=2, allow_nan=False))

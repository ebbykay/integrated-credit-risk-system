"""Rerun the 2015 base policy with measured loss and repayment rates.

The published policy assumes that charged-off loans lose 60% of principal and
that repaid loans make all 36 payments. This follow-up replaces both with rates
measured on loans issued before 2015. The model, pools, budget, loss-limit share
and term cost stay the same, and so do the published results.

The comparison was fixed in docs/DECISIONS.md before it ran on real loans.
"""
import argparse
import json
from pathlib import Path

import joblib

from .audit import fingerprint
from .backtest import COST_RATE, LOSS_RATE, load_pools, monthly_outcomes, summarise
from .rate_experiment import DRAWS, SEED, paired_change

RANKINGS = ('lowest_risk', 'highest_expected_value')


def measured(outcomes, issued='before_2015'):
    """Rates weighted by dollars, by default from loans issued before 2015 only."""
    return dict(loss_rate=outcomes['severity'][issued]['cash_loss_rate'],
                repaid_share=outcomes['repayment'][issued]['share_of_contractual_payments'])


def confirm_published(totals, monthly):
    """Stop unless the original assumptions reproduce the published base portfolios."""
    if len(totals) != len(monthly):
        raise ValueError('Expected one pool for each published month')
    for month, row in zip(sorted(monthly), totals):
        published = monthly[month]['base']['portfolio']
        for ours, theirs in (('loans', 'count'), ('capital', 'capital'), ('expected_net_value', 'expected_net_value')):
            if abs(row[ours] - published[theirs]) > 1e-6 * max(1, abs(published[theirs])):
                raise ValueError(f'{month} {theirs} differs from the published portfolio')


def run(source, model, outcomes, reports):
    audit = json.loads((reports / 'full_file_audit_2026_11_21.json').read_text())
    published = json.loads((reports / 'monthly_portfolios_2015.json').read_text())
    outcomes = json.loads(outcomes.read_text())
    if fingerprint(source) != audit['source']['sha256'] or audit['data_quality_blockers']:
        raise ValueError('Clean matching full-file audit required')
    if outcomes['source_sha256'] != audit['source']['sha256']:
        raise ValueError('Outcome rates come from a different source file')
    if fingerprint(model) != published['model_sha256']:
        raise ValueError('Model differs from the verified portfolio model')
    pools, checks = load_pools(source, joblib.load(model), '2015-01', '2015-12',
                               sum(audit['partitions']['test'].values()))
    assumptions = {'original': dict(loss_rate=LOSS_RATE, repaid_share=1.), 'measured': measured(outcomes)}
    totals, portfolios = {}, {}
    for name, values in assumptions.items():
        totals[name], limits = monthly_outcomes(pools, **values)
        portfolios[name] = {k: summarise(rows, limits) for k, rows in totals[name].items()}
    confirm_published(totals['original']['optimiser'], published['monthly'])
    return dict(
        experiment='Measured loss and repayment rates in the base policy',
        status='Follow-up on 2015 loans whose outcomes were already studied. Published results are unchanged.',
        source_sha256=audit['source']['sha256'], model_sha256=published['model_sha256'],
        assumptions=assumptions, cost_rate=COST_RATE, source_checks=checks, test_2015=portfolios,
        change_from_original=paired_change(totals['original']['optimiser'], totals['measured']['optimiser']),
        optimiser_less_ranking={
            name: {ranking: paired_change(rows[ranking], rows['optimiser'])['realised_net_value']
                   for ranking in RANKINGS} for name, rows in totals.items()},
        bootstrap=dict(unit='issue month', replicates=DRAWS, seed=SEED))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('source', 'model'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    parser.add_argument('--outcomes', type=Path, default=Path('reports/loan_outcomes.json'))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, args.outcomes, args.reports), indent=2, allow_nan=False))

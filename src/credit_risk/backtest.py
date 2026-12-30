"""Loan-level check of selected portfolios against recorded cash flows.

Answers three questions the aggregate reports cannot:
1. Did selected loans charge off more often than predicted, using matched weights?
2. What did the selected loans actually return, given recorded payments and recoveries?
3. Does the prediction error rise with the contractual price, which the model excludes?

It also tests one remedy. The charge-off multiplier is estimated on portfolios
selected from July-December 2014 and applied unchanged to 2015.

Outcome fields are used for evaluation only and never reach the model.
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np

from .audit import fingerprint
from .portfolio import allocate, fill, sample_pools, score_pool

LOSS_RATE, COST_RATE = 0.6, 0.1  # Defaults in portfolio.allocate.
CASH_FIELDS = ('total_pymnt', 'total_rec_prncp', 'total_rec_int', 'total_rec_late_fee',
               'recoveries', 'collection_recovery_fee', 'funded_amnt')


def load_pool(month, rows, saved):
    """Turn source rows into vectors, keeping outcomes apart from the model's inputs."""
    def column(name):
        return np.array([float(r[name]) for r in rows])
    cash = {name: column(name) for name in CASH_FIELDS}
    principal = column('loan_amnt')
    parts = cash['total_rec_prncp'] + cash['total_rec_int'] + cash['total_rec_late_fee'] + cash['recoveries']
    problems = {
        'payment_components_disagree': int((np.abs(cash['total_pymnt'] - parts) > 1).sum()),
        'funded_amount_differs': int((cash['funded_amnt'] != principal).sum())}
    return dict(month=month, rows=rows, principal=principal, instalment=column('installment'),
                probability=score_pool(saved, month, rows),
                charged=np.array([r['loan_status'] == 'Charged Off' for r in rows]),
                received=cash['total_pymnt'] - cash['collection_recovery_fee']), problems


def load_pools(source, saved, first, last, expected_loans):
    pools, seen = sample_pools(source, first, last)
    if sum(seen.values()) != expected_loans:
        raise ValueError(f'Cohort {first} to {last} failed reconciliation')
    loaded, problems, loans = [], {}, 0
    for month, rows in sorted(pools.items()):
        pool, found = load_pool(month, rows, saved)
        loaded.append(pool)
        loans += len(rows)
        for name, count in found.items():
            problems[name] = problems.get(name, 0) + count
    for name, count in problems.items():
        # The realised cash calculation relies on both identities.
        if count > .01 * loans:
            raise ValueError(f'{name} on {count} of {loans} sampled loans; check the source fields')
    return loaded, dict(problems, sampled_loans=loans)


def outcome(pool, mask, probability, loss_rate=LOSS_RATE, repaid_share=1.):
    """Additive totals for one pool, so months can be summed before taking ratios.

    Realised net value follows the objective's convention: the term cost is
    deducted from repaid loans only. The cost on charged-off principal is
    reported separately so it can be subtracted.
    """
    a, m, y, cash = [pool[k][mask] for k in ('principal', 'instalment', 'charged', 'received')]
    p = probability[mask]
    surplus = repaid_share * 36 * m - a * (1 + COST_RATE)
    return dict(
        loans=int(mask.sum()), capital=a.sum(),
        predicted_charge_offs=p.sum(), observed_charge_offs=int(y.sum()),
        predicted_charged_capital=(p * a).sum(), observed_charged_capital=a[y].sum(),
        expected_loss=(loss_rate * p * a).sum(), loss_at_assumed_rate=loss_rate * a[y].sum(),
        realised_charge_off_loss=(a - cash)[y].sum(),
        contractual_payments_repaid=(36 * m)[~y].sum(), received_from_repaid=cash[~y].sum(),
        expected_net_value=((1 - p) * surplus - loss_rate * p * a).sum(),
        realised_net_value=(cash - a)[y].sum() + (cash - a * (1 + COST_RATE))[~y].sum(),
        unallocated_cost_on_charge_offs=COST_RATE * a[y].sum())


def ratio(top, bottom):
    return float(top / bottom) if bottom else None


def summarise(totals, limits):
    """Pool monthly totals and derive rates with matching numerators and denominators."""
    t = {key: float(sum(row[key] for row in totals)) for key in totals[0]}
    return dict(
        t, predicted_rate=ratio(t['predicted_charge_offs'], t['loans']),
        observed_rate=ratio(t['observed_charge_offs'], t['loans']),
        predicted_rate_capital_weighted=ratio(t['predicted_charged_capital'], t['capital']),
        observed_rate_capital_weighted=ratio(t['observed_charged_capital'], t['capital']),
        realised_loss_rate=ratio(t['realised_charge_off_loss'], t['observed_charged_capital']),
        repaid_cash_share=ratio(t['received_from_repaid'], t['contractual_payments_repaid']),
        loss_limit=float(sum(limits)),
        months_realised_loss_over_limit=sum(
            bool(r['realised_charge_off_loss'] > cap) for r, cap in zip(totals, limits)))


def monthly_outcomes(pools, multiplier=1.0, loss_rate=LOSS_RATE, repaid_share=1.):
    """Apply the base policy and two rankings to every pool, keeping months separate."""
    totals, limits = {}, []
    for pool in pools:
        a, m = pool['principal'], pool['instalment']
        p = np.minimum(1, multiplier * pool['probability'])
        chosen, report = allocate(a, m, p, loss_rate=loss_rate, repaid_share=repaid_share)
        limits.append(report['loss_limit'])
        loss = loss_rate * p * a
        value = (1 - p) * (repaid_share * 36 * m - a * (1 + COST_RATE)) - loss
        masks = {'optimiser': chosen, 'all_candidates': np.ones(len(a), dtype=bool)}
        for name, order in (('lowest_risk', np.argsort(p, kind='stable')),
                            ('highest_expected_value', np.argsort(-value, kind='stable'))):
            masks[name] = fill(order, a, loss, value, report['budget'], report['loss_limit'])
        for name, mask in masks.items():
            totals.setdefault(name, []).append(outcome(pool, mask, p, loss_rate, repaid_share))
    return totals, limits


def evaluate(pools, multiplier=1.0):
    totals, limits = monthly_outcomes(pools, multiplier)
    return {name: summarise(rows, limits) for name, rows in totals.items()}


def selection_multiplier(result):
    """Capital-weighted observed over predicted rate among the optimiser's loans."""
    chosen = result['optimiser']
    multiplier = ratio(chosen['observed_charged_capital'], chosen['predicted_charged_capital'])
    if not multiplier:
        raise ValueError('No charge-offs among loans selected from validation pools')
    return multiplier


def price_bands(pools, bands=5):
    """Compare predicted and observed rates across contractual payment per dollar lent."""
    price = np.concatenate([36 * x['instalment'] / x['principal'] for x in pools])
    p = np.concatenate([x['probability'] for x in pools])
    y = np.concatenate([x['charged'] for x in pools])
    group = np.searchsorted(np.quantile(price, np.linspace(0, 1, bands + 1)[1:-1]), price, side='left')
    return [dict(band=b + 1, loans=int((group == b).sum()),
                 mean_payments_per_dollar=float(price[group == b].mean()),
                 predicted=float(p[group == b].mean()), observed=float(y[group == b].mean()))
            for b in range(bands) if (group == b).any()]


def run(source, model, reports):
    audit = json.loads((reports / 'full_file_audit_2026_11_21.json').read_text())
    monthly = json.loads((reports / 'monthly_portfolios_2015.json').read_text())
    if fingerprint(source) != audit['source']['sha256'] or audit['data_quality_blockers']:
        raise ValueError('Clean matching full-file audit required')
    if fingerprint(model) != monthly['model_sha256']:
        raise ValueError('Model differs from the verified portfolio model')
    saved = joblib.load(model)

    def cohort(name, first, last):
        return load_pools(source, saved, first, last, sum(audit['partitions'][name].values()))
    earlier, earlier_checks = cohort('validation', '2014-07', '2014-12')
    before = evaluate(earlier)
    multiplier = selection_multiplier(before)
    pools, checks = cohort('test', '2015-01', '2015-12')
    return dict(
        source_sha256=audit['source']['sha256'], model_sha256=monthly['model_sha256'],
        loss_rate=LOSS_RATE, cost_rate=COST_RATE,
        source_checks={'validation': earlier_checks, 'test': checks},
        validation_2014={'published_probabilities': before},
        multiplier_from_validation=multiplier,
        test_2015={'published_probabilities': evaluate(pools),
                   'adjusted_probabilities': evaluate(pools, multiplier)},
        test_price_bands=price_bands(pools))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('source', 'model'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, args.reports), indent=2, allow_nan=False))

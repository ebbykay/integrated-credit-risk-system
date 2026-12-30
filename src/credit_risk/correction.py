"""Correct the risk estimates of the loans the optimiser selects.

The optimiser favours loans whose risk is understated. This experiment adds the
interest rate to the model and then shifts every estimate by the error seen
among the loans it would have selected in the previous six months. January-June
2014 sets the shift for July-December 2014, which decides the rule. July-December
2014 then sets the shift for 2015, which is a follow-up on studied outcomes.

The protocol was fixed in docs/DECISIONS.md before any run on real loans.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logit

from .backtest import COST_RATE, LOSS_RATE, load_pools, monthly_outcomes, ratio, summarise
from .cohort import FEATURES
from .measured_rates import RANKINGS, confirm_published, measured
from .portfolio import allocate
from .rate_experiment import DRAWS, SEED, fit_with_rate, gap, paired_change, prepare, rescore

WINDOWS = {'calibration': ('2014-01', '2014-06'), 'validation': ('2014-07', '2014-12'),
           'test': ('2015-01', '2015-12')}
PREVIOUS = {'validation': 'calibration', 'test': 'validation'}
VARIANTS = ('published', 'with_rate', 'published_shifted', 'with_rate_shifted')
CANDIDATE = 'with_rate_shifted'


def selection_shift(pools, **assumptions):
    """Log-odds shift that makes predicted and observed risk agree among selected loans, by principal."""
    p, y, a = [], [], []
    for pool in pools:
        chosen, _ = allocate(pool['principal'], pool['instalment'], pool['probability'], **assumptions)
        p.append(pool['probability'][chosen])
        y.append(pool['charged'][chosen])
        a.append(pool['principal'][chosen])
    p, y, a = [np.concatenate(v) for v in (p, y, a)]
    if not 0 < y.sum() < len(y):
        raise ValueError('Selected loans need both outcomes to estimate a shift')
    odds = logit(np.clip(p, 1e-6, 1 - 1e-6))
    return float(brentq(lambda shift: (a * (expit(odds + shift) - y)).sum(), -10, 10))


def shifted(pools, shift):
    return [dict(pool, probability=expit(logit(np.clip(pool['probability'], 1e-6, 1 - 1e-6)) + shift))
            for pool in pools]


def gap_interval(rows):
    """Selection gap interval, resampling issue months."""
    error = np.array([r['observed_charged_capital'] - r['predicted_charged_capital'] for r in rows], dtype=float)
    capital = np.array([r['capital'] for r in rows], dtype=float)
    draws = np.random.default_rng(SEED).integers(len(rows), size=(DRAWS, len(rows)))
    return np.quantile(error[draws].sum(1) / np.maximum(capital[draws].sum(1), 1e-9), [.025, .975]).tolist()


def decide(before, after, change):
    """The fixed 2014 rule for the correction, under the original loss and repayment assumptions."""
    gaps = gap(before), gap(after)
    checks = dict(
        selection_gap_reduced=(None not in gaps and abs(gaps[1]) < abs(gaps[0])
                               and change['selection_gap']['interval_95pct'][1] < 0),
        realised_net_value_not_lower=change['realised_net_value']['change'] >= 0)
    return dict(checks, supports_correction=all(checks.values()))


def compare(scored, assumptions):
    """Evaluate every variant and assumption set. scored[variant][window] holds that model's pools."""
    portfolios, totals, shifts = {}, {}, {}
    for policy, by_window in assumptions.items():
        for variant in VARIANTS:
            model = variant.removesuffix('_shifted')
            for window, earlier in PREVIOUS.items():
                values, pools = by_window[window], scored[model][window]
                if variant != model:
                    shift = selection_shift(scored[model][earlier], **values)
                    shifts.setdefault(policy, {}).setdefault(variant, {})[window] = shift
                    pools = shifted(pools, shift)
                rows, limits = monthly_outcomes(pools, **values)
                totals[policy, variant, window] = rows
                summary = {k: summarise(r, limits) for k, r in rows.items()}
                chosen = summary['optimiser']
                portfolios.setdefault(policy, {}).setdefault(variant, {})[window] = dict(
                    summary, selection_gap=gap(chosen), selection_gap_interval_95pct=gap_interval(rows['optimiser']),
                    realised_return_on_capital=ratio(chosen['realised_net_value'], chosen['capital']))

    def change(window, before, after):
        return paired_change(totals[(*before, window)]['optimiser'], totals[(*after, window)]['optimiser'])
    base, candidate = ('original', 'published'), ('original', CANDIDATE)
    final = ('measured', CANDIDATE)
    first = change('validation', base, candidate)
    rule = decide(portfolios['original']['published']['validation']['optimiser'],
                  portfolios['original'][CANDIDATE]['validation']['optimiser'], first)
    second = change('validation', candidate, final)
    rule['supports_measured_rates_with_correction'] = bool(
        rule['supports_correction'] and second['realised_net_value']['change'] > 0)
    return dict(
        decision_2014=dict(rule, correction_change=first, measured_rates_change=second),
        shifts=shifts, portfolios=portfolios,
        test_change_from_published={
            f'{policy}_{variant}': change('test', base, (policy, variant))
            for policy in assumptions for variant in VARIANTS if (policy, variant) != base},
        test_optimiser_less_ranking={
            f'{policy}_{variant}': {
                r: paired_change(totals[policy, variant, 'test'][r],
                                 totals[policy, variant, 'test']['optimiser'])['realised_net_value'] for r in RANKINGS}
            for policy in assumptions for variant in VARIANTS}), totals


def run(source, model, outcomes, reports):
    audit, published, saved, parts = prepare(source, model, reports)
    outcomes = json.loads(outcomes.read_text())
    if outcomes['source_sha256'] != audit['source']['sha256']:
        raise ValueError('Outcome rates come from a different source file')
    models = {'published': dict(saved, columns=list(FEATURES)), 'with_rate': fit_with_rate(published, parts)}
    pools, checks = {}, {}
    for window, (first, last) in WINDOWS.items():
        pools[window], checks[window] = load_pools(source, saved, first, last, len(parts[window]))
    scored = {name: {w: rescore(p, fitted) for w, p in pools.items()} for name, fitted in models.items()}
    original = dict(loss_rate=LOSS_RATE, repaid_share=1.)
    assumptions = {'original': dict.fromkeys(PREVIOUS, original),
                   # 2014 uses loans issued in 2012-2013 only, so the rule never sees its own outcomes.
                   'measured': {'validation': measured(outcomes, 'development'), 'test': measured(outcomes)}}
    result, totals = compare(scored, assumptions)
    confirm_published(totals['original', 'published', 'test']['optimiser'],
                      json.loads((reports / 'monthly_portfolios_2015.json').read_text())['monthly'])
    return dict(
        experiment='Interest rate and a shift learned from the previous six months of selected loans',
        status='Exploratory follow-up. Published results are unchanged.',
        source_sha256=audit['source']['sha256'], assumptions=assumptions, cost_rate=COST_RATE,
        source_checks=checks, candidate=CANDIDATE, **result,
        bootstrap=dict(unit='issue month', replicates=DRAWS, seed=SEED))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('source', 'model'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    parser.add_argument('--outcomes', type=Path, default=Path('reports/loan_outcomes.json'))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, args.outcomes, args.reports), indent=2, allow_nan=False))

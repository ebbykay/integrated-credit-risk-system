"""Portfolio loss distribution, correlation, risk grades and stress tests.

Uses only committed aggregate reports. Each month's selected loans are treated
as equal in size and probability, because loan-level vectors are private. Real
portfolios with unequal loans have somewhat wider loss distributions.

Loss rate and cost rate are the project's hypothetical assumptions. The Basel
"other retail" correlation is a comparison value, not a regulatory calculation.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

LOSS_RATE = 0.6  # Default adverse loss rate in credit_risk.portfolio.allocate.
SEED = 42
DRAWS = 20000
NODES, WEIGHTS = np.polynomial.hermite_e.hermegauss(80)
WEIGHTS = WEIGHTS / WEIGHTS.sum()
GRADES = 'ABCDEFG'


def conditional(p, rho, factor):
    """One-factor Gaussian default probability given the common factor (high is bad)."""
    return norm.cdf((norm.ppf(p) + math.sqrt(rho) * factor) / math.sqrt(1 - rho))


def asset_correlation(loans, defaults):
    """Moment estimate from cohort counts, matching the chance that two loans both default."""
    n, d = np.asarray(loans, dtype=float), np.asarray(defaults, dtype=float)
    p, both = (d / n).mean(), (d * (d - 1) / (n * (n - 1))).mean()
    if not 0 < p < 1 or both <= p * p:
        return 0.0

    def gap(rho):
        return WEIGHTS @ conditional(p, rho, NODES) ** 2 - both
    return float(brentq(gap, 1e-12, .9))


def correlation_interval(loans, defaults, draws=2000):
    rng = np.random.default_rng(SEED)
    n, d = np.asarray(loans), np.asarray(defaults)
    picks = rng.integers(0, len(n), (draws, len(n)))
    return np.quantile([asset_correlation(n[i], d[i]) for i in picks], [.025, .975]).tolist()


def basel_other_retail(p):
    weight = (1 - math.exp(-35 * p)) / (1 - math.exp(-35))
    return .03 * weight + .16 * (1 - weight)


def simulate(p, loss, surplus, rho, draws=DRAWS, seed=SEED):
    """Charge-off counts, losses and net values when one factor affects every loan."""
    p, loss, surplus = [np.asarray(v, dtype=float) for v in (p, loss, surplus)]
    rng = np.random.default_rng(seed)
    counts, losses, values = [], [], []
    for size in [1000] * (draws // 1000) + ([draws % 1000] if draws % 1000 else []):
        chance = conditional(p, rho, rng.standard_normal((size, 1)))
        bad = rng.random((size, len(p))) < chance
        counts.append(bad.sum(1))
        losses.append(bad @ loss)
        values.append((~bad) @ surplus - losses[-1])
    return [np.concatenate(v) for v in (counts, losses, values)]


def distribution(losses, values, limit):
    tail = np.quantile(losses, .99)
    return dict(expected_loss=float(losses.mean()), unexpected_loss=float(losses.std()),
                **{f'loss_{name}': float(np.quantile(losses, q)) for name, q in
                   (('95pct', .95), ('99pct', .99), ('99_9pct', .999))},
                expected_shortfall_99pct=float(losses[losses >= tail].mean()),
                chance_loss_over_limit=float((losses > limit).mean()),
                expected_net_value=float(values.mean()),
                chance_negative_net_value=float((values < 0).mean()))


def score(p):
    """Points: 600 at ten repaid loans per charge-off, plus 20 each time the odds double."""
    return 600 + 20 * np.log2((1 - np.asarray(p)) / np.asarray(p) / 10)


def grades(bands):
    """Fixed probability bands as grades. The last two published bands are merged."""
    rows = [dict(b, charged=b['loans'] * b['observed'], total=b['loans'] * b['mean_prediction']) for b in bands]
    last = rows.pop()
    rows[-1] = {k: last[k] if k == 'upper' else rows[-1][k] + (last[k] if k in ('loans', 'charged', 'total') else 0)
                for k in rows[-1]}
    return [dict(grade=g, probability_from=r['lower'], probability_to=r['upper'], loans=r['loans'],
                 predicted=r['total'] / r['loans'], observed=r['charged'] / r['loans'],
                 score_at_mean=float(score(r['total'] / r['loans'])),
                 loss_per_100_lent_at_observed_rate=100 * LOSS_RATE * r['charged'] / r['loans'])
            for g, r in zip(GRADES, rows)]


def base_portfolio(monthly):
    """Expand each month's selected pool into identical loans that reproduce its totals."""
    p, capital, surplus, charged, limit = [], [], [], 0, 0
    for policies in monthly['monthly'].values():
        row = policies['base']
        pool = row['portfolio']
        n = pool['count']
        chance = pool['expected_loss'] / (LOSS_RATE * pool['capital'])
        p += [chance] * n
        capital += [pool['capital'] / n] * n
        surplus += [(pool['expected_net_value'] + pool['expected_loss']) / (1 - chance) / n] * n
        charged += round(n * row['observed_charge_off_share_selected'])
        limit += row['loss_limit']
    return np.array(p), np.array(capital), np.array(surplus), charged, limit


def analyse(reports):
    def read(name):
        return json.loads((reports / name).read_text(encoding='utf-8'))
    audit, monthly = read('full_file_audit_2026_11_21.json'), read('monthly_portfolios_2015.json')
    diagnostics = read('diagnostics_2015.json')
    if monthly['source_sha256'] != audit['source']['sha256'] or diagnostics['model_sha256'] != monthly['model_sha256']:
        raise ValueError('Reports come from different source data or models')

    def cohorts(first, last):
        rows = [c for month, c in audit['retrospective_cohorts'].items() if first <= month <= last]
        return [sum(c.values()) for c in rows], [c['Charged Off'] for c in rows]
    earlier, later = cohorts('2012-01', '2014-12'), cohorts('2015-01', '2015-12')
    p, capital, surplus, charged, limit = base_portfolio(monthly)
    observed = charged / len(p)
    uplift = observed / p.mean()
    rhos = {'independent': 0.0, 'estimated_2012_2014': asset_correlation(*earlier),
            'basel_other_retail': basel_other_retail(p.mean())}
    simulated = {}
    for name, rho in rhos.items():
        simulated[name] = {'correlation': rho}
        for case, chance in (('predicted_risk', p), ('observed_risk', np.minimum(1, p * uplift))):
            counts, losses, values = simulate(chance, LOSS_RATE * capital, surplus, rho)
            simulated[name][case] = distribution(losses, values, limit)
            if case == 'predicted_risk':
                simulated[name]['chance_of_observed_charge_offs_or_more'] = float((counts >= charged).mean())

    def stressed(rate, loss_rate):
        chance = np.minimum(1, p * rate / p.mean())
        return float(((1 - chance) * surplus - chance * loss_rate * capital).sum())
    return dict(
        source_sha256=monthly['source_sha256'], model_sha256=monthly['model_sha256'],
        note='Selected loans within a month are treated as alike. Loss and cost rates are assumptions.',
        portfolio=dict(loans=len(p), capital=float(capital.sum()), loss_limit=float(limit),
                       predicted_rate=float(p.mean()), observed_charge_offs=charged, observed_rate=observed),
        correlation=dict(estimated_2012_2014=rhos['estimated_2012_2014'],
                         interval_95pct=correlation_interval(*earlier),
                         follow_up_2015=asset_correlation(*later), cohorts=len(earlier[0])),
        simulation=dict(simulated, draws=DRAWS, seed=SEED),
        stress=[dict(charge_off_rate=rate, loss_rate=loss, expected_net_value=stressed(rate, loss))
                for rate in (float(p.mean()), observed, observed * 1.25, observed * 1.5) for loss in (.6, .8, 1.)],
        grades_2015=grades(diagnostics['calibration_bands']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    print(json.dumps(analyse(parser.parse_args().reports), indent=2, allow_nan=False))

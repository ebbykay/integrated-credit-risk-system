"""Analyses the methodology chapter promised and the earlier reports lack.

1. Which borrower and loan characteristics go with charge-off.
2. How calibration changes the loans each classifier selects.
3. What a tighter expected-loss limit costs.

Totals only. Definitions are recorded in docs/DECISIONS.md.
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from .audit import fingerprint
from .backtest import COST_RATE, LOSS_RATE, load_pools, outcome, summarise
from .cohort import CATEGORIES, FEATURES, verified_cohort_hash
from .comparison import calibrate, logits
from .model_decisions import recover
from .portfolio import allocate, feature_frame

BANDS = 5
FRONTIER = (.25, .5, .75, 1.)
METHODS = ('raw', 'sigmoid', 'isotonic')


def rate_table(group, charged, labels=None):
    counts = pd.DataFrame({'group': group, 'charged': charged}).groupby('group', observed=True).charged.agg(['size', 'sum'])
    return [dict(group=str(labels[k]) if labels is not None else str(k), loans=int(n), charged_off=int(c),
                 rate=float(c / n)) for k, (n, c) in counts.iterrows()]


def mean_or_none(values):
    return float(values.mean()) if len(values) else None


def numeric_feature(values, charged, year):
    """Equal-sized bands, medians and two effect sizes for one numeric feature."""
    known = values.notna()
    x, y, when = values[known], charged[known], year[known]
    edges = np.unique(np.quantile(x, np.linspace(0, 1, BANDS + 1)))
    band = np.clip(np.searchsorted(edges[1:-1], x, side='left'), 0, max(len(edges) - 2, 0))
    names = {b: f'{x[band == b].min():g} to {x[band == b].max():g}' for b in np.unique(band)}
    paid, bad = x[~y], x[y]
    spread = np.sqrt((paid.var() + bad.var()) / 2)
    by_year = {int(k): [mean_or_none(y[(when == k) & (band == b)]) for b in (band.min(), band.max())]
               for k in np.unique(when)}
    return dict(missing=int((~known).sum()), mean=float(x.mean()), standard_deviation=float(x.std()),
                quartiles=np.quantile(x, [.25, .5, .75]).tolist(),
                median_fully_paid=float(paid.median()), median_charged_off=float(bad.median()),
                standardised_mean_difference=float((bad.mean() - paid.mean()) / spread) if spread else 0.,
                roc_auc=float(roc_auc_score(y, x)), bands=rate_table(band, y, names),
                lowest_and_highest_band_rate_by_year=by_year)


def thirds(values):
    cuts = values.quantile([1 / 3, 2 / 3])
    return values.map(lambda v: np.nan if pd.isna(v) else 1 + (v > cuts.iloc[0]) + (v > cuts.iloc[1]))


def describe(data):
    charged, year = data.charge_off.astype(bool), data.issue_month.str[:4].astype(int)
    result = {'loans': len(data), 'charged_off': int(charged.sum()), 'numeric': {}, 'categories': {}}
    for name in FEATURES:
        if name in CATEGORIES:
            result['categories'][name] = rate_table(data[name].fillna('Missing'), charged)
        else:
            result['numeric'][name] = numeric_feature(data[name], charged, year)
    income, debt = thirds(data.annual_inc), thirds(data.dti)
    result['income_by_debt_burden'] = [
        dict(income_third=int(i), debt_to_income_third=int(d), loans=len(part), rate=float(part.mean()))
        for (i, d), part in charged.groupby([income.rename('income'), debt.rename('debt')])]
    return result


def odds_ratios(model):
    """Regularised logistic coefficients. Numeric ratios are per standard deviation."""
    if not hasattr(model['pipeline'][-1], 'coef_'):
        return None  # Synthetic checks replace this model with a constant.
    names = model['pipeline'][0].get_feature_names_out()
    return {str(n): float(np.exp(b)) for n, b in zip(names, model['pipeline'][-1].coef_[0])}


def calibrators(model, cal):
    score = model['pipeline'].predict_proba(cal[list(FEATURES)])[:, 1]
    return {'raw': None, 'sigmoid': LogisticRegression(C=1e6).fit(logits(score), cal.charge_off),
            'isotonic': IsotonicRegression(out_of_bounds='clip').fit(score, cal.charge_off)}


def assumed_payoff(pool, mask):
    """Equation 15: recorded outcomes valued at the assumed gains and losses."""
    a, m, y = [pool[k][mask] for k in ('principal', 'instalment', 'charged')]
    return float((36 * m - a * (1 + COST_RATE))[~y].sum() - LOSS_RATE * a[y].sum())


def calibration_effect(models, cal, pools, features):
    report = {}
    for name, model in models.items():
        fitted, masks, report[name] = calibrators(model, cal), {}, {'selected_method': model['method']}
        for method in METHODS:
            rows, limits, payoff, masks[method] = [], [], 0., []
            for pool, x in zip(pools, features):
                p = calibrate(method, fitted[method], model['pipeline'].predict_proba(x)[:, 1])
                mask, result = allocate(pool['principal'], pool['instalment'], p)
                rows.append(outcome(pool, mask, p))
                limits.append(result['loss_limit'])
                payoff += assumed_payoff(pool, mask)
                masks[method].append(mask)
            report[name][method] = dict(summarise(rows, limits), assumed_payoff_on_recorded_outcomes=payoff)
        for method in METHODS:
            report[name][method]['shared_with_raw'] = int(
                sum((a & b).sum() for a, b in zip(masks[method], masks['raw'])))
    return report


def loss_frontier(pools):
    """Limits at shares of the loss the optimiser would take with capital as the only limit."""
    rows = {share: [] for share in FRONTIER}
    for pool in pools:
        inputs = pool['principal'], pool['instalment'], pool['probability']
        _, free = allocate(*inputs, loss_share=1.)
        for share in FRONTIER:
            limit = min(1., share * free['portfolio']['expected_loss'] / free['budget'] + 1e-12)
            mask, _ = allocate(*inputs, loss_share=limit)
            rows[share].append(outcome(pool, mask, pool['probability']))
    return [dict(limit_share_of_unconstrained_loss=share,
                 **{k: float(sum(r[k] for r in part)) for k in (
                     'loans', 'capital', 'expected_loss', 'expected_net_value', 'observed_charge_offs',
                     'realised_charge_off_loss', 'realised_net_value')}) for share, part in rows.items()]


def run(source, cohort, model_path, reports):
    def read(name):
        return json.loads((reports / name).read_text(encoding='utf-8'))
    audit, spec = read('full_file_audit_2026_11_21.json'), read('four_model_comparison.json')
    published = read('monthly_portfolios_2015.json')
    if fingerprint(source) != audit['source']['sha256'] or fingerprint(model_path) != published['model_sha256']:
        raise ValueError('Source or model differs from the published run')
    cohort_hash = verified_cohort_hash(cohort, spec)
    data = pd.read_csv(cohort)
    dev, cal, test = [data[data.partition == k] for k in ('development', 'calibration', 'test')]
    saved, models = joblib.load(model_path), {}
    for name, detail in spec['models'].items():
        models[name] = recover(name, detail, dev, cal, saved)
        p = calibrate(models[name]['method'], models[name]['calibrator'],
                      models[name]['pipeline'].predict_proba(test[list(FEATURES)])[:, 1])
        if abs(np.mean((p - test.charge_off) ** 2) - detail['test']['brier']) > 1e-8:
            raise ValueError('Brier mismatch: ' + name)
    pools, checks = load_pools(source, saved, '2015-01', '2015-12', len(test))
    features = [feature_frame(pool['month'], pool['rows']) for pool in pools]
    effect = calibration_effect(models, cal, pools, features)
    base = sum(m['base']['portfolio']['expected_net_value'] for m in published['monthly'].values())
    if abs(effect['XGBoost'][saved['method']]['expected_net_value'] - base) > .01:
        raise ValueError('Published base portfolios were not reproduced')
    return dict(source_sha256=audit['source']['sha256'], cohort_sha256=cohort_hash,
                model_sha256=published['model_sha256'], source_checks=checks,
                characteristics=describe(data), logistic_odds_ratios=odds_ratios(models['Logistic Regression']),
                calibration_effect_2015=effect, loss_limit_frontier_2015=loss_frontier(pools))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('source', 'cohort', 'model_path'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    print(json.dumps(run(**vars(parser.parse_args())), indent=2, allow_nan=False))

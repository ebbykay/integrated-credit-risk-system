"""Separate experiment: does giving the model the interest rate reduce selection risk?

The published model excludes the interest rate while the portfolio objective
rewards high instalments. This experiment adds the contractual rate and changes
nothing else: same XGBoost settings, development loans, calibration window,
sigmoid method, candidate pools and base policy. Published results stay as they are.

The protocol was fixed in docs/DECISIONS.md before any run on real loans. The
rule uses July-December 2014 only. The 2015 outcomes informed the hypothesis, so
the 2015 comparison is a follow-up analysis and not an untouched test.
"""
import argparse
import csv
import gzip
import json
from collections import Counter
from itertools import islice
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .audit import fingerprint, partition
from .backtest import load_pools, monthly_outcomes, price_bands, selection_multiplier, summarise
from .baselines import preprocessing
from .cohort import FEATURES, parse_month, transform
from .comparison import calibrate, candidates, logits
from .evaluation import extended
from .portfolio import feature_frame

RATE = 'int_rate'
SEED, DRAWS = 42, 10000


def parse_rate(value):
    """Annual percentage rate at origination, for example 13.56 or 13.56%."""
    rate = float(value.strip().removesuffix('%'))
    if not 0 < rate < 100:
        raise ValueError(f'Interest rate outside 0-100%: {value!r}')
    return rate


def read_cohort(source):
    """Rebuild the approved modelling cohort with the origination rate alongside."""
    def eligible():
        with gzip.open(source, 'rt', encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream):
                if (row['term'].strip() != '36 months' or row['application_type'] != 'Individual'
                        or row['loan_status'] not in ('Fully Paid', 'Charged Off')):
                    continue
                month = parse_month(row['issue_d'])
                split = partition(month) if month else None
                if split:
                    yield {**transform(row, month, Counter()), RATE: parse_rate(row[RATE]), 'partition': split,
                        'charge_off': int(row['loan_status'] == 'Charged Off')}
    records, blocks = eligible(), []
    while block := list(islice(records, 25000)):
        blocks.append(pd.DataFrame(block, columns=[*FEATURES, RATE, 'partition', 'charge_off']).replace('', np.nan))
    return pd.concat(blocks, ignore_index=True)


def fit(pipeline, columns, dev, cal):
    pipeline.fit(dev[columns], dev.charge_off)
    raw = pipeline.predict_proba(cal[columns])[:, 1]
    return dict(pipeline=pipeline, method='sigmoid', columns=columns,
                calibrator=LogisticRegression(C=1e6).fit(logits(raw), cal.charge_off))


def predict(model, frame):
    raw = model['pipeline'].predict_proba(frame[model['columns']])[:, 1]
    return calibrate(model['method'], model['calibrator'], raw)


def rescore(pools, model):
    scored = []
    for pool in pools:
        frame = feature_frame(pool['month'], pool['rows'])
        frame[RATE] = [parse_rate(r[RATE]) for r in pool['rows']]
        scored.append(dict(pool, probability=predict(model, frame)))
    return scored


def gap(summary):
    """Selection error on the scale limited by the expected-loss constraint, if any loan was funded."""
    if not summary['loans']:
        return None
    return summary['observed_rate_capital_weighted'] - summary['predicted_rate_capital_weighted']


def paired_change(before, after):
    """Change in realised net value and selection gap, resampling whole issue months."""
    def column(rows, name):
        return np.array([float(r[name]) for r in rows])

    def statistic(rows, draws):
        capital = column(rows, 'capital')[draws].sum(axis=-1)
        error = (column(rows, 'observed_charged_capital') - column(rows, 'predicted_charged_capital'))[draws].sum(axis=-1)
        return column(rows, 'realised_net_value')[draws].sum(axis=-1), error / np.maximum(capital, 1e-9)
    months = len(before)
    draws = np.random.default_rng(SEED).integers(months, size=(DRAWS, months))
    result = {}
    for name, x, y, px, py in zip(('realised_net_value', 'selection_gap'),
                                  statistic(before, draws), statistic(after, draws),
                                  statistic(before, np.arange(months)), statistic(after, np.arange(months))):
        result[name] = dict(change=float(py - px),
                            interval_95pct=np.quantile(y - x, [.025, .975]).tolist())
    return result


def brier_change(y, before, after):
    """Mean paired change in squared error with a normal 95% interval across loans."""
    y = np.asarray(y, dtype=float)
    change = (after - y) ** 2 - (before - y) ** 2
    margin = 1.96 * change.std(ddof=1) / np.sqrt(len(change))
    return dict(change=float(change.mean()),
                interval_95pct=[float(change.mean() - margin), float(change.mean() + margin)])


def decide(brier, portfolio, before, after):
    """The fixed 2014 rule. Lower point estimates alone would also reward noise."""
    checks = dict(
        validation_brier_reduced=brier['interval_95pct'][1] < 0,
        validation_selection_gap_reduced=(
            None not in (before, after) and abs(after) < abs(before)
            and portfolio['selection_gap']['interval_95pct'][1] < 0))
    return dict(checks, supports_rate_model=all(checks.values()))


def prepare(source, model, reports):
    """Check every input, rebuild the cohort and return it with the published model and its settings."""
    def read(name):
        return json.loads((reports / name).read_text())
    audit = read('full_file_audit_2026_11_21.json')
    published = read('four_model_comparison.json')['models']['XGBoost']
    if fingerprint(source) != audit['source']['sha256'] or audit['data_quality_blockers']:
        raise ValueError('Clean matching full-file audit required')
    if fingerprint(model) != read('monthly_portfolios_2015.json')['model_sha256']:
        raise ValueError('Model differs from the verified portfolio model')
    saved = joblib.load(model)
    data = read_cohort(source)
    parts = {name: data[data.partition == name] for name in audit['partitions']}
    for name, expected in audit['partitions'].items():
        if len(parts[name]) != sum(expected.values()) or parts[name].charge_off.sum() != expected['Charged Off']:
            raise ValueError(f'{name} cohort failed reconciliation')

    return audit, published, saved, parts


def fit_with_rate(published, parts):
    """The published XGBoost settings with the contractual rate as one more input."""
    xgb = candidates()['XGBoost'][published['candidate_index']]
    return fit(make_pipeline(preprocessing([RATE]), clone(xgb)), [*FEATURES, RATE],
               parts['development'], parts['calibration'])


def run(source, model, reports):
    audit, published, saved, parts = prepare(source, model, reports)
    dev, cal = parts['development'], parts['calibration']
    models = {
        'published': dict(saved, columns=list(FEATURES)),
        'with_rate': fit_with_rate(published, parts),
        # Shows how much the lender's own price already says about risk.
        'rate_only': fit(make_pipeline(StandardScaler(), LogisticRegression()), [RATE], dev, cal)}
    scores = {name: {split: extended(parts[split].charge_off, predict(m, parts[split]))
                     for split in ('validation', 'test')} for name, m in models.items()}
    if abs(scores['published']['test']['brier'] - published['test']['brier']) > 1e-8:
        raise ValueError('Rebuilt cohort does not reproduce the published test Brier score')

    pools, checks = {}, {}
    for split, first, last in (('validation', '2014-07', '2014-12'), ('test', '2015-01', '2015-12')):
        pools[split], checks[split] = load_pools(source, saved, first, last, len(parts[split]))
    outcomes, portfolios, bands, multiplier = {}, {}, {}, None
    for name, fitted in models.items():
        portfolios[name] = {}
        for split in pools:
            scored = rescore(pools[split], fitted)
            totals, limits = monthly_outcomes(scored)
            portfolios[name][split] = {k: summarise(rows, limits) for k, rows in totals.items()}
            outcomes[name, split] = totals['optimiser']
            if split == 'test':
                bands[name] = price_bands(scored)
        if name == 'published':
            # The alternative remedy from credit_risk.backtest, on the same loans.
            multiplier = selection_multiplier(portfolios[name]['validation'])
            totals, limits = monthly_outcomes(pools['test'], multiplier)
            portfolios['published_with_multiplier'] = {
                'test': {k: summarise(rows, limits) for k, rows in totals.items()}}
            outcomes['published_with_multiplier', 'test'] = totals['optimiser']

    earlier = {name: gap(portfolios[name]['validation']['optimiser']) for name in models}
    validation = parts['validation']
    brier = brier_change(validation.charge_off, predict(models['published'], validation),
                         predict(models['with_rate'], validation))
    portfolio = paired_change(outcomes['published', 'validation'], outcomes['with_rate', 'validation'])
    return dict(
        experiment='Contractual interest rate added to the published XGBoost specification',
        status='Exploratory follow-up. Published results are unchanged.',
        source_sha256=audit['source']['sha256'], published_model_sha256=fingerprint(model),
        versions=dict(sklearn=sklearn.__version__, xgboost=xgboost.__version__,
                      numpy=np.__version__, pandas=pd.__version__),
        source_checks=checks, multiplier_from_validation=multiplier,
        decision_2014=dict(decide(brier, portfolio, earlier['published'], earlier['with_rate']),
                           validation_brier=brier, validation_portfolio=portfolio,
                           validation_selection_gaps=earlier),
        classification=scores, portfolios=portfolios, test_price_bands=bands,
        test_change_from_published={
            name: paired_change(outcomes['published', 'test'], outcomes[name, 'test'])
            for name in ('with_rate', 'rate_only', 'published_with_multiplier')},
        bootstrap=dict(unit='issue month', replicates=DRAWS, seed=SEED))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('source', 'model'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, args.reports), indent=2, allow_nan=False))

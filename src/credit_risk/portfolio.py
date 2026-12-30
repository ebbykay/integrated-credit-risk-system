"""Monthly whole-loan selection using the saved probability model."""
import argparse
import csv
import gzip
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp

from .audit import fingerprint
from .cohort import FEATURES, parse_month, transform


def fill(order, capital, loss, value, budget, limit):
    """Fund positive-value loans in the given order while both limits allow."""
    mask = np.zeros(len(capital), dtype=bool)
    remaining, capacity = budget, limit
    for i in order:
        if value[i] > 0 and capital[i] <= remaining and loss[i] <= capacity:
            mask[i] = True
            remaining -= capital[i]
            capacity -= loss[i]
    return mask


def allocate(principal, instalment, probability, budget_share=.25, loss_share=.1,
             loss_rate=.6, cost_rate=.1, repaid_share=1.):
    """Return feasible selections and aggregate hypothetical payoffs.

    repaid_share is the part of contractual payments received from repaid loans.
    It falls below one when borrowers repay early.
    """
    capital, monthly, p = [np.asarray(v, dtype=float) for v in (principal, instalment, probability)]
    if capital.ndim != 1 or not len(capital) or capital.shape != monthly.shape or capital.shape != p.shape:
        raise ValueError('Expected equally sized nonempty vectors')
    if not all(np.isfinite(v).all() for v in (capital, monthly, p)):
        raise ValueError('Nonfinite input')
    if (capital <= 0).any() or (monthly <= 0).any() or ((p < 0) | (p > 1)).any():
        raise ValueError('Invalid principal, instalment or probability')
    if not all(0 <= v <= 1 for v in (budget_share, loss_share, loss_rate, cost_rate, repaid_share)):
        raise ValueError('Scenario shares must be between zero and one')
    budget = budget_share * capital.sum()
    limit = loss_share * budget
    loss = p * loss_rate * capital
    value = (1-p) * (repaid_share*36*monthly - capital*(1+cost_rate)) - loss
    solution = milp(-value, integrality=np.ones(len(p)), bounds=Bounds(0, 1),
                    constraints=LinearConstraint(np.vstack([capital, loss]), -np.inf, [budget, limit]),
                    options={'time_limit': 30, 'mip_rel_gap': .0001})
    if solution.x is None or solution.status not in (0, 1):
        raise RuntimeError(solution.message)
    selected = solution.x > .5
    if np.max(np.abs(solution.x-selected.astype(float))) > 1e-5:
        raise RuntimeError('Nonintegral incumbent')

    def summary(mask):
        used, exposure = capital[mask].sum(), loss[mask].sum()
        if used > budget + 1e-5 or exposure > limit + 1e-5:
            raise RuntimeError('Returned allocation exceeds a constraint')
        return dict(count=int(mask.sum()), capital=float(used), expected_loss=float(exposure),
                    expected_net_value=float(value[mask].sum()))

    def greedy(order):
        return summary(fill(order, capital, loss, value, budget, limit))

    rng = np.random.default_rng(42)
    draws = [greedy(rng.permutation(len(p))) for _ in range(100)]
    return selected, dict(budget=float(budget), loss_limit=float(limit), solver_status=int(solution.status),
                          solver_message=solution.message, relative_gap=float(solution.mip_gap),
                          portfolio=summary(selected), lowest_risk=greedy(np.argsort(p, kind='stable')),
                          highest_expected_value=greedy(np.argsort(-value, kind='stable')),
                          random_mean={k: float(np.mean([d[k] for d in draws])) for k in draws[0]})


def sample_pools(source, first='2015-01', last='2015-12'):
    """Uniform reservoir per month in source order, independent of label within resolved loans."""
    pools, seen, rngs = defaultdict(list), Counter(), {}
    with gzip.open(source, 'rt', newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            month = parse_month(row['issue_d'].strip())
            if not month or not first <= month <= last or row['term'].strip() != '36 months':
                continue
            if row['application_type'] != 'Individual' or row['loan_status'] not in ('Fully Paid', 'Charged Off'):
                continue
            seen[month] += 1
            pool = pools[month]
            if len(pool) < 1000:
                pool.append(row)
            else:
                if month not in rngs:
                    rngs[month] = random.Random(42 + int(month[-2:]))
                pos = rngs[month].randrange(seen[month])
                if pos < 1000:
                    pool[pos] = row
    return pools, seen


def feature_frame(month, rows):
    """Approved model inputs for one month's source rows."""
    features = pd.DataFrame([transform(r, month, Counter()) for r in rows], columns=FEATURES)
    return features.replace('', np.nan)


def score_pool(saved, month, rows):
    """Calibrated charge-off probabilities for one month's source rows."""
    from .comparison import calibrate

    features = feature_frame(month, rows)
    raw = saved['pipeline'].predict_proba(features)[:, 1]
    return calibrate(saved['method'], saved['calibrator'], raw)


def run(source, model, audit):
    manifest = json.loads(audit.read_text())
    digest = fingerprint(source)
    if digest != manifest['source']['sha256'] or manifest['data_quality_blockers']:
        raise ValueError('Clean matching full-file audit required')
    pools, seen = sample_pools(source)
    if sum(seen.values()) != sum(manifest['partitions']['test'].values()) or len(pools) != 12:
        raise ValueError('Test cohort failed reconciliation')
    saved = joblib.load(model)
    results = {}
    scenarios = {'base': {}, 'smaller_budget': {'budget_share': .1}, 'larger_budget': {'budget_share': .5},
                 'tighter_loss_limit': {'loss_share': .05}, 'looser_loss_limit': {'loss_share': .15},
                 'lower_loss_rate': {'loss_rate': .4}, 'higher_loss_rate': {'loss_rate': 1.},
                 'zero_cost': {'cost_rate': 0.}, 'higher_cost': {'cost_rate': .2}}
    for month, rows in sorted(pools.items()):
        p = score_pool(saved, month, rows)
        observed = np.array([r['loan_status'] == 'Charged Off' for r in rows])
        results[month] = {}
        for scenario, settings in scenarios.items():
            mask, result = allocate([r['loan_amnt'] for r in rows], [r['installment'] for r in rows], p, **settings)
            result['observed_charge_off_share_selected'] = float(observed[mask].mean()) if mask.any() else None
            results[month][scenario] = result
    return dict(source_sha256=digest, model_sha256=fingerprint(model), scipy_version=scipy.__version__,
                scenario_overrides=scenarios, eligible_counts=dict(seen), monthly=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'model', 'audit'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.model, args.audit), indent=2, allow_nan=False))

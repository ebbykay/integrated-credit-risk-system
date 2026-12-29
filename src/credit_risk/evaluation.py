"""Extended test metrics for the four locked classifiers. No refit choices are made here."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score, roc_curve

from .audit import fingerprint
from .cohort import FEATURES, verified_cohort_hash


def extended(y, p):
    y, p = np.asarray(y), np.asarray(p, dtype=float)
    fpr, tpr, _ = roc_curve(y, p)
    top = np.argsort(-p, kind='stable')[:max(1, len(p) // 10)]
    return dict(log_loss=float(log_loss(y, p, labels=[0, 1])), ks=float((tpr - fpr).max()),
                gini=float(2 * roc_auc_score(y, p) - 1), brier=float(np.mean((p - y) ** 2)),
                mean_prediction=float(p.mean()), observed=float(y.mean()),
                charge_offs_in_riskiest_tenth=float(y[top].sum() / y.sum()))


def run(cohort, model, reports):
    from .model_decisions import predict, recover

    spec = json.loads((reports / 'four_model_comparison.json').read_text())
    digest = verified_cohort_hash(cohort, spec)
    data = pd.read_csv(cohort)
    dev, cal, test = [data[data.partition == k] for k in ('development', 'calibration', 'test')]
    saved = joblib.load(model)
    y = test.charge_off.to_numpy()
    prior = np.full(len(y), dev.charge_off.mean())
    results = {}
    for name, detail in spec['models'].items():
        scores = extended(y, predict(recover(name, detail, dev, cal, saved), test[list(FEATURES)]))
        if abs(scores['brier'] - detail['test']['brier']) > 1e-8:
            raise ValueError('Brier mismatch: ' + name)
        results[name] = scores
    return dict(cohort_sha256=digest, model_sha256=fingerprint(model), test_loans=len(y),
                constant_development_rate=dict(
                    probability=float(prior[0]), brier=float(np.mean((prior - y) ** 2)),
                    log_loss=float(log_loss(y, prior, labels=[0, 1]))),
                models=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('cohort', 'model'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    print(json.dumps(run(**vars(parser.parse_args())), indent=2, allow_nan=False))

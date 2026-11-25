"""Reproduce the locked 2015 Brier scores and assess calibration and paired differences."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from .audit import fingerprint
from .comparison import FEATURES, calibrate, candidates, logits, preprocessing


def run(cohort, model, comparison):
    prior = json.loads(comparison.read_text())
    if fingerprint(cohort) != prior['cohort_sha256']:
        raise ValueError('Cohort differs from model comparison')
    data = pd.read_csv(cohort)
    dev, cal, test = [data.loc[data.partition == split] for split in ('development', 'calibration', 'test')]
    saved = joblib.load(model)
    xgb = calibrate(saved['method'], saved['calibrator'], saved['pipeline'].predict_proba(test[list(FEATURES)])[:, 1])
    spec = prior['models']['Random Forest']
    if spec['method'] != 'sigmoid':
        raise ValueError('Expected locked sigmoid Random Forest')
    forest = make_pipeline(preprocessing(), candidates()['Random Forest'][spec['candidate_index']])
    forest.fit(dev[list(FEATURES)], dev.charge_off)
    sigmoid = LogisticRegression(C=1e6).fit(logits(forest.predict_proba(cal[list(FEATURES)])[:, 1]), cal.charge_off)
    rf = sigmoid.predict_proba(logits(forest.predict_proba(test[list(FEATURES)])[:, 1]))[:, 1]
    y = test.charge_off.to_numpy()
    losses = [(p-y)**2 for p in (xgb, rf)]
    for name, loss in zip(('XGBoost', 'Random Forest'), losses):
        if abs(loss.mean() - prior['models'][name]['test']['brier']) > 1e-8:
            raise ValueError('Brier score failed reproduction: ' + name)
    bands = []
    edges = [0, .05, .10, .15, .20, .25, .30, .40, 1.]
    for low, high in zip(edges, edges[1:]):
        use = (xgb >= low) & ((xgb < high) if high < 1 else (xgb <= high))
        if use.any():
            bands.append(dict(lower=low, upper=high, loans=int(use.sum()),
                              mean_prediction=float(xgb[use].mean()), observed=float(y[use].mean())))
    assert sum(b['loans'] for b in bands) == len(y)
    delta = losses[0] - losses[1]
    monthly = pd.DataFrame({'month': test.issue_month.to_numpy(), 'delta': delta}).groupby('month').delta.agg(['sum','count'])
    rng = np.random.default_rng(42)
    draws = rng.integers(len(monthly), size=(10000, len(monthly)))
    boot = monthly['sum'].to_numpy()[draws].sum(axis=1) / monthly['count'].to_numpy()[draws].sum(axis=1)
    slope = LogisticRegression(C=1e6).fit(logits(xgb), y)
    return dict(test_loans=len(y), cohort_sha256=prior['cohort_sha256'], model_sha256=fingerprint(model),
                calibration_bands=bands, mean_prediction=float(xgb.mean()), observed=float(y.mean()),
                calibration_intercept=float(slope.intercept_[0]), calibration_slope=float(slope.coef_[0,0]),
                brier_difference_xgb_minus_rf=float(delta.mean()),
                paired_issue_month_bootstrap_95pct=np.quantile(boot, [.025,.975]).tolist(),
                bootstrap_months=len(monthly), replicates=len(draws), seed=42)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('cohort','model','comparison'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.cohort, args.model, args.comparison), indent=2, allow_nan=False))

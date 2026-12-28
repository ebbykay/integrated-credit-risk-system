"""Compare fixed models using matched permutations and identical monthly loan pools."""
import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from .audit import fingerprint
from .cohort import verified_cohort_hash
from .comparison import FEATURES, calibrate, candidates, logits, preprocessing
from .portfolio import allocate, sample_pools, transform


def recover(name, spec, dev, cal, saved):
    if name == 'XGBoost':
        return saved
    pipe = make_pipeline(preprocessing(), candidates()[name][spec['candidate_index']])
    pipe.fit(dev[list(FEATURES)], dev.charge_off)
    scores = pipe.predict_proba(cal[list(FEATURES)])[:, 1]
    method = spec['method']
    obj = None
    if method == 'isotonic':
        obj = IsotonicRegression(out_of_bounds='clip').fit(scores, cal.charge_off)
    elif method == 'sigmoid':
        obj = LogisticRegression(C=1e6).fit(logits(scores), cal.charge_off)
    elif method != 'raw':
        raise ValueError(method)
    return dict(pipeline=pipe, method=method, calibrator=obj)


def predict(model, x):
    return calibrate(model['method'], model['calibrator'], model['pipeline'].predict_proba(x)[:, 1])


def importance(model, sample):
    x = sample[list(FEATURES)].copy()
    y = sample.charge_off.to_numpy()
    baseline = np.mean((predict(model, x)-y)**2)
    out = {}
    for field in FEATURES:
        original = x[field].to_numpy(copy=True)
        changes = []
        for seed in range(5):
            x[field] = np.random.default_rng(seed).permutation(original)
            changes.append(float(np.mean((predict(model, x)-y)**2) - baseline))
        x[field] = original
        out[field] = changes
    return out


def run(source, cohort, model_path, reports):
    def read(name):
        return json.loads((reports / name).read_text())
    audit = read('full_file_audit_2026_11_21.json')
    spec = read('four_model_comparison.json')
    if fingerprint(source) != audit['source']['sha256']:
        raise ValueError('Input fingerprint mismatch')
    cohort_hash = verified_cohort_hash(cohort, spec)
    data = pd.read_csv(cohort)
    dev, cal, val, test = [data[data.partition == k] for k in ('development','calibration','validation','test')]
    sample = val.sample(n=10000, random_state=42)
    saved = joblib.load(model_path)
    models, changes = {}, {}
    for name, detail in spec['models'].items():
        fitted = recover(name, detail, dev, cal, saved)
        err = np.mean((predict(fitted, test[list(FEATURES)])-test.charge_off)**2)
        if abs(err-detail['test']['brier']) > 1e-8:
            raise ValueError('Brier mismatch: '+name)
        models[name] = fitted
        changes[name] = importance(fitted, sample)
    pools, seen = sample_pools(source)
    if sum(seen.values()) != len(test) or len(pools) != 12:
        raise ValueError('Unexpected pool counts')
    summary = {n: Counter() for n in models}
    overlap = Counter()
    for month, rows in sorted(pools.items()):
        x = pd.DataFrame([transform(r, month, Counter()) for r in rows], columns=FEATURES).replace('',np.nan)
        labels = np.array([r['loan_status']=='Charged Off' for r in rows])
        masks = {}
        for name, fitted in models.items():
            mask, result = allocate([r['loan_amnt'] for r in rows], [r['installment'] for r in rows], predict(fitted,x))
            masks[name] = mask
            summary[name].update(result['portfolio'])
            summary[name]['observed_charge_offs'] += int(labels[mask].sum())
        for a,b in combinations(models,2):
            overlap[a+' / '+b] += int((masks[a] & masks[b]).sum())
    return dict(source_sha256=audit['source']['sha256'], cohort_sha256=cohort_hash,
                model_sha256=fingerprint(model_path), validation_sample=10000, sample_seed=42,
                permutation_brier_increases=changes, base_portfolios=summary, intersection_counts=overlap)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source','cohort','model_path','reports'):
        parser.add_argument(name,type=Path)
    print(json.dumps(run(**vars(parser.parse_args())),indent=2,allow_nan=False))

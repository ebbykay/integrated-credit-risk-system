"""Chronological four-classifier research comparison. Run with python -m credit_risk.comparison."""
import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (brier_score_loss, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score, recall_score)
from sklearn.pipeline import make_pipeline
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from .audit import fingerprint
from .baselines import metrics, preprocessing
from .cohort import FEATURES


def candidates():
    return {
        'Logistic Regression': [LogisticRegression(C=c, max_iter=1000) for c in (.1, 1)],
        'Decision Tree': [DecisionTreeClassifier(max_depth=d, min_samples_leaf=100,
                                                 random_state=42) for d in (5, 8)],
        'Random Forest': [RandomForestClassifier(n_estimators=100, max_depth=d,
                          min_samples_leaf=40, random_state=42, n_jobs=2) for d in (8, 14)],
        'XGBoost': [XGBClassifier(n_estimators=140, max_depth=d, learning_rate=.07,
                    tree_method='hist', n_jobs=2, random_state=42) for d in (3, 5)]}


def tune(dev, options):
    scores = [[] for _ in options]
    for start, end in [('2013-01', '2013-06'), ('2013-07', '2013-12')]:
        earlier = dev[dev.issue_month < start]
        later = dev[dev.issue_month.between(start, end)]
        prep = preprocessing()
        x = prep.fit_transform(earlier[list(FEATURES)])
        z = prep.transform(later[list(FEATURES)])
        for model, losses in zip(options, scores):
            fitted = clone(model).fit(x, earlier.charge_off)
            losses.append(brier_score_loss(later.charge_off, fitted.predict_proba(z)[:, 1]))
    best = int(np.argmin(np.mean(scores, axis=1)))
    return options[best], scores, best


def logits(p):
    p = np.clip(p, 1e-8, 1-1e-8)
    return np.log(p / (1-p)).reshape(-1, 1)


def calibrate(method, model, p):
    if method == 'raw':
        return p
    if method == 'sigmoid':
        return model.predict_proba(logits(p))[:, 1]
    return model.predict(p)


def choose_threshold(y, p):
    precision, recall, thresholds = precision_recall_curve(y, p)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-15)
    return float(thresholds[np.argmax(f1)])


def evaluate(y, p, threshold):
    predicted = p >= threshold
    return dict(metrics(y, p), f1=float(f1_score(y, predicted)),
                precision=float(precision_score(y, predicted, zero_division=0)),
                recall=float(recall_score(y, predicted)), threshold=threshold,
                confusion_matrix=confusion_matrix(y, predicted, labels=[0, 1]).tolist())


def run(path, output):
    output.mkdir(parents=True, exist_ok=False)
    data = pd.read_csv(path)
    dev, cal, val = [data[data.partition == s] for s in ('development', 'calibration', 'validation')]
    report = {'cohort_sha256': fingerprint(path), 'versions': {'sklearn': sklearn.__version__,
              'numpy': np.__version__, 'pandas': pd.__version__, 'xgboost': xgboost.__version__},
              'selection_metric': 'minimum validation Brier score', 'models': {}}
    fitted = {}
    for name, options in candidates().items():
        print('Fitting', name, file=sys.stderr, flush=True)
        model, losses, index = tune(dev, options)
        pipe = make_pipeline(preprocessing(), clone(model)).fit(dev[list(FEATURES)], dev.charge_off)
        c = pipe.predict_proba(cal[list(FEATURES)])[:, 1]
        v = pipe.predict_proba(val[list(FEATURES)])[:, 1]
        methods = {'raw': None, 'sigmoid': LogisticRegression(C=1e6).fit(logits(c), cal.charge_off),
                   'isotonic': IsotonicRegression(out_of_bounds='clip').fit(c, cal.charge_off)}
        alternatives = {m: calibrate(m, obj, v) for m, obj in methods.items()}
        briers = {m: float(brier_score_loss(val.charge_off, p)) for m, p in alternatives.items()}
        method = min(briers, key=briers.get)
        threshold = choose_threshold(val.charge_off, alternatives[method])
        report['models'][name] = {'candidate_fold_briers': losses, 'candidate_index': index,
                                  'calibration_briers': briers, 'method': method,
                                  'validation': evaluate(val.charge_off, alternatives[method], threshold)}
        fitted[name] = (pipe, methods[method], method, threshold)
    winner = min(fitted, key=lambda name: report['models'][name]['validation']['brier'])
    report['selected'] = winner
    test = data[data.partition == 'test']
    report['counts'] = {s: int(n) for s, n in data.partition.value_counts().items()}
    for name, (pipe, obj, method, threshold) in fitted.items():
        p = calibrate(method, obj, pipe.predict_proba(test[list(FEATURES)])[:, 1])
        report['models'][name]['test'] = evaluate(test.charge_off, p, threshold)
    joblib.dump(dict(zip(('pipeline','calibrator','method','threshold'), fitted[winner])),
                output / 'selected.joblib', compress=3)
    (output / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    run(args.cohort, args.output)

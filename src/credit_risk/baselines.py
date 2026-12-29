"""Run fixed research baselines and evaluate on validation loans."""
import argparse
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .audit import fingerprint
from .cohort import CATEGORIES, FEATURES


def preprocessing(extra=()):
    """Prepare the approved features, plus any extra numeric fields named by an experiment."""
    continuous = [field for field in FEATURES if field not in CATEGORIES] + list(extra)
    return ColumnTransformer([
        ('numeric', make_pipeline(SimpleImputer(strategy='median'), StandardScaler()), continuous),
        ('categorical', make_pipeline(SimpleImputer(strategy='constant', fill_value='Unknown'),
                                      OneHotEncoder(handle_unknown='ignore')), list(CATEGORIES)),
    ])


def metrics(labels, probabilities):
    return {'roc_auc': float(roc_auc_score(labels, probabilities)),
            'average_precision': float(average_precision_score(labels, probabilities)),
            'brier': float(brier_score_loss(labels, probabilities))}


def run(path):
    blocks = [part.loc[part.partition != 'test'] for part in pd.read_csv(path, chunksize=25000)]
    data = pd.concat(blocks, ignore_index=True)
    train, cal, val = [data.loc[data.partition == name] for name in ('development', 'calibration', 'validation')]
    models = {'logistic_regression': LogisticRegression(max_iter=1000, random_state=42),
              'decision_tree': DecisionTreeClassifier(max_depth=6, min_samples_leaf=100, random_state=42)}
    result = {}
    for name, model in models.items():
        pipe = Pipeline([('prepare', preprocessing()), ('model', model)])
        pipe.fit(train[list(FEATURES)], train.charge_off)
        probabilities = pipe.predict_proba(val[list(FEATURES)])[:, 1]
        calibration_scores = pipe.predict_proba(cal[list(FEATURES)])[:, 1]
        def log_odds(scores):
            p = np.clip(scores, 1e-8, 1 - 1e-8)
            return np.log(p / (1 - p)).reshape(-1, 1)
        sigmoid = LogisticRegression(C=1e6).fit(log_odds(calibration_scores), cal.charge_off)
        adjusted = sigmoid.predict_proba(log_odds(probabilities))[:, 1]
        result[name] = {'raw': metrics(val.charge_off, probabilities),
                        'sigmoid': metrics(val.charge_off, adjusted)}
    return {'cohort_sha256': fingerprint(path), 'python': platform.python_version(),
            'sklearn': sklearn.__version__, 'pandas': pd.__version__, 'numpy': np.__version__,
            'n_development': len(train), 'n_calibration': len(cal), 'n_validation': len(val),
            'validation_positive_rate': float(val.charge_off.mean()), 'validation': result}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', type=Path)
    print(json.dumps(run(parser.parse_args().cohort), indent=2))

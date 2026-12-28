"""Compare regenerated research results with the published aggregate reports."""
import argparse
import json
import math
from pathlib import Path

from .audit import fingerprint
from .cohort import verified_cohort_hash


def compare(expected, actual, path):
    """Stop at the first difference and identify the affected metric."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        if expected.keys() != actual.keys():
            raise ValueError(f'{path} has different fields: {sorted(expected.keys() ^ actual.keys())}')
        for key, value in expected.items():
            compare(value, actual[key], f'{path}.{key}')
    elif isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            raise ValueError(f'{path} has a different length')
        for index, value in enumerate(expected):
            compare(value, actual[index], f'{path}[{index}]')
    elif isinstance(expected, float) and type(actual) in (int, float):
        if not math.isclose(expected, actual, rel_tol=1e-12, abs_tol=1e-10):
            raise ValueError(f'{path} differs: {expected} vs {actual}')
    elif type(expected) is not type(actual) or expected != actual:
        raise ValueError(f'{path} differs: {expected} vs {actual}')


def verify(cohort, run, reports):
    models = json.loads((run / 'comparison.json').read_text())
    portfolios = json.loads((run / 'monthly.json').read_text())
    reference = json.loads((reports / 'four_model_comparison.json').read_text())
    monthly = json.loads((reports / 'monthly_portfolios_2015.json').read_text())

    # A new run has its own compressed table and serialised model.
    compare(verified_cohort_hash(cohort, reference), models.pop('cohort_sha256'), 'cohort_sha256')
    compare(fingerprint(run / 'selected.joblib'), portfolios['model_sha256'], 'model_sha256')
    reference.pop('cohort_sha256')
    reference.pop('replay_cohort_sha256', None)
    compare(reference, models, 'classification')
    compare(monthly, portfolios, 'allocation')
    decisions = sum(len(policies) for policies in portfolios['monthly'].values())
    return f"Matched {len(models['models'])} classifiers and {decisions} monthly policy results."


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--reports', type=Path, default=Path('reports'))
    args = parser.parse_args()
    try:
        print(verify(args.cohort, args.run, args.reports))
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f'Verification failed: {error}\n')

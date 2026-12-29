"""Run the interest rate experiment on lenders whose prices do and do not reflect hidden risk."""
import json
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import make_pipeline

from credit_risk.audit import audit, fingerprint
from credit_risk.baselines import preprocessing
from credit_risk.cohort import FEATURES, export
from credit_risk.comparison import candidates
from credit_risk.rate_experiment import RATE, decide, fit, gap, paired_change, parse_rate, predict, run
from tests.synthetic import ALL_MONTHS, synthetic_loans, write_source


def experiment(root, priced, seed=7):
    """Train a published-style model through the real cohort export, then run the experiment."""
    source = root / 'loans.csv.gz'
    write_source(source, synthetic_loans(150, ALL_MONTHS, priced, seed))
    manifest = root / 'full_file_audit_2026_11_21.json'
    manifest.write_text(json.dumps(audit(source)))
    export(source, root / 'cohort.csv.gz', manifest)
    data = pd.read_csv(root / 'cohort.csv.gz')
    dev, cal, test = [data[data.partition == k] for k in ('development', 'calibration', 'test')]
    model = fit(make_pipeline(preprocessing(), clone(candidates()['XGBoost'][0])), list(FEATURES), dev, cal)
    brier = float(np.mean((predict(model, test) - test.charge_off) ** 2))
    path = root / 'selected.joblib'
    joblib.dump({k: model[k] for k in ('pipeline', 'calibrator', 'method')}, path)
    (root / 'monthly_portfolios_2015.json').write_text(json.dumps({'model_sha256': fingerprint(path)}))
    (root / 'four_model_comparison.json').write_text(json.dumps(
        {'models': {'XGBoost': {'candidate_index': 0, 'test': {'brier': brier}}}}))
    return source, path


class RateExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results, cls.paths = {}, {}
        for priced in (True, False):
            directory = tempfile.TemporaryDirectory()
            cls.addClassCleanup(directory.cleanup)
            root = Path(directory.name)
            cls.paths[priced] = (*experiment(root, priced), root)
            cls.results[priced] = run(*cls.paths[priced])

    def test_informative_price_closes_the_selection_gap(self):
        result = self.results[True]
        self.assertTrue(result['decision_2014']['supports_rate_model'])
        books = {name: row['test']['optimiser'] for name, row in result['portfolios'].items()}
        self.assertGreater(gap(books['published']), .05)
        self.assertLess(abs(gap(books['with_rate'])), .5 * gap(books['published']))
        change = result['test_change_from_published']['with_rate']
        self.assertLess(change['selection_gap']['interval_95pct'][1], 0)
        self.assertGreater(change['realised_net_value']['interval_95pct'][0], 0)

    def test_random_price_is_not_credited(self):
        result = self.results[False]
        # The point estimate improves by chance here, so the rule must look at uncertainty.
        self.assertLess(result['decision_2014']['validation_brier']['change'], 0)
        self.assertFalse(result['decision_2014']['supports_rate_model'])
        self.assertLess(abs(result['classification']['rate_only']['test']['gini']), .1)

    def test_only_the_rate_is_added(self):
        source, model, root = self.paths[True]
        self.assertEqual(self.results[True]['published_model_sha256'], fingerprint(model))
        self.assertNotIn(RATE, FEATURES)
        numeric = preprocessing([RATE]).transformers[0][2]
        self.assertEqual(numeric[:-1], preprocessing().transformers[0][2])
        self.assertEqual(numeric[-1], RATE)

    def test_changed_published_score_stops_the_run(self):
        source, model, root = self.paths[True]
        path = root / 'four_model_comparison.json'
        original = path.read_text()
        self.addCleanup(path.write_text, original)
        report = json.loads(original)
        report['models']['XGBoost']['test']['brier'] += 1e-6
        path.write_text(json.dumps(report))
        with self.assertRaisesRegex(ValueError, 'does not reproduce'):
            run(source, model, root)

    def test_rule_needs_both_checks(self):
        better, worse = {'interval_95pct': [-2, -1]}, {'interval_95pct': [-2, 1]}
        self.assertTrue(decide(better, {'selection_gap': better}, .07, .01)['supports_rate_model'])
        self.assertFalse(decide(worse, {'selection_gap': better}, .07, .01)['supports_rate_model'])
        self.assertFalse(decide(better, {'selection_gap': worse}, .07, .01)['supports_rate_model'])
        # Overcorrecting past zero by more than the original error is no improvement.
        self.assertFalse(decide(better, {'selection_gap': better}, .07, -.09)['supports_rate_model'])
        self.assertFalse(decide(better, {'selection_gap': better}, .07, None)['supports_rate_model'])

    def test_rate_formats(self):
        self.assertEqual(parse_rate(' 13.56%'), 13.56)
        self.assertEqual(parse_rate('13.56'), 13.56)
        for value in ('', '0', '135'):
            with self.assertRaises(ValueError):
                parse_rate(value)

    def test_paired_change_uses_matched_months(self):
        def month(value, observed):
            return dict(capital=100, realised_net_value=value, predicted_charged_capital=10,
                        observed_charged_capital=observed)
        before = [month(v, 30) for v in (0, 1000)]
        after = [month(v, 20) for v in (5, 1005)]
        change = paired_change(before, after)
        self.assertEqual(change['realised_net_value'], {'change': 10, 'interval_95pct': [10, 10]})
        self.assertAlmostEqual(change['selection_gap']['change'], -.1)

    def test_no_funded_loans_has_no_gap(self):
        self.assertIsNone(gap({'loans': 0}))

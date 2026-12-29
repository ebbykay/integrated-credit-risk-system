"""Exercise the backtest on synthetic loans with known cash flows and a planted pricing effect."""
import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from credit_risk.audit import audit, fingerprint
from credit_risk.backtest import CASH_FIELDS, load_pool, outcome, run, summarise
from credit_risk.baselines import preprocessing
from credit_risk.cohort import FEATURES, REQUIRED
from credit_risk.comparison import logits
from credit_risk.evaluation import extended

MONTHS = [(2014, m) for m in range(7, 13)] + [(2015, m) for m in range(1, 13)]
NAMES = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()


def synthetic_loans(per_month=150):
    """The lender prices a risk signal that the classifier never sees."""
    rng = np.random.default_rng(7)
    rows = []
    for year, month in MONTHS:
        for _ in range(per_month):
            fico = int(rng.integers(132, 160)) * 5
            hidden = rng.normal()
            risk = 1 / (1 + np.exp(-(-1.9 - (fico - 730) / 60 + .9 * hidden)))
            principal = int(rng.integers(20, 200)) * 100
            instalment = round(principal * (1.13 + .5 * risk) / 36, 2)
            charged = rng.random() < risk
            paid = round(principal * .3, 2) if charged else round(36 * instalment, 2)
            recovered = round(principal * .05, 2) if charged else 0
            rows.append({
                'id': str(len(rows)), 'issue_d': f'{NAMES[month - 1]}-{year}', 'term': '36 months',
                'loan_status': 'Charged Off' if charged else 'Fully Paid', 'application_type': 'Individual',
                'loan_amnt': principal, 'funded_amnt': principal, 'installment': instalment,
                'annual_inc': 60000, 'dti': 15, 'delinq_2yrs': 0, 'inq_last_6mths': 0, 'pub_rec': 0,
                'pub_rec_bankruptcies': 0, 'open_acc': 8, 'total_acc': 20, 'revol_bal': 5000,
                'revol_util': 40, 'purpose': 'car', 'emp_length': '5 years', 'home_ownership': 'RENT',
                'fico_range_low': fico - 2, 'fico_range_high': fico + 2, 'earliest_cr_line': 'Jan-2000',
                'total_pymnt': round(paid + recovered, 2), 'total_rec_prncp': paid, 'total_rec_int': 0,
                'total_rec_late_fee': 0, 'recoveries': recovered,
                'collection_recovery_fee': round(recovered * .2, 2)})
    return rows


class BacktestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.rows = synthetic_loans()
        cls.source = cls.root / 'loans.csv.gz'
        with gzip.open(cls.source, 'wt', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=sorted(cls.rows[0]))
            writer.writeheader()
            writer.writerows(cls.rows)
        # Fitted in sample: the check concerns selection error, and the hidden signal stays unseen.
        frame = pd.DataFrame({**{f: [r.get(f) for r in cls.rows] for f in FEATURES},
                              'fico_midpoint': [r['fico_range_low'] + 2 for r in cls.rows],
                              'credit_age_months': 180})[list(FEATURES)]
        labels = [r['loan_status'] == 'Charged Off' for r in cls.rows]
        pipe = make_pipeline(preprocessing(), LogisticRegression(max_iter=1000)).fit(frame, labels)
        scores = pipe.predict_proba(frame)[:, 1]
        cls.model = cls.root / 'model.joblib'
        cls.saved = dict(pipeline=pipe, method='sigmoid', threshold=.5,
                         calibrator=LogisticRegression(C=1e6).fit(logits(scores), labels))
        joblib.dump(cls.saved, cls.model)
        # The audit flags the absent early partitions, which this test does not use.
        manifest = audit(cls.source)
        manifest['data_quality_blockers'] = []
        (cls.root / 'full_file_audit_2026_11_21.json').write_text(json.dumps(manifest))
        (cls.root / 'monthly_portfolios_2015.json').write_text(
            json.dumps({'model_sha256': fingerprint(cls.model)}))
        cls.result = run(cls.source, cls.model, cls.root)

    def test_required_fields_are_covered(self):
        self.assertLessEqual(REQUIRED | set(CASH_FIELDS), set(self.rows[0]))

    def test_known_cash_flows(self):
        pool = dict(principal=np.array([1000., 2000.]), instalment=np.array([35., 70.]),
                    charged=np.array([False, True]), received=np.array([1200., 700.]))
        row = outcome(pool, np.array([True, True]), np.array([.1, .2]))
        self.assertAlmostEqual(row['realised_charge_off_loss'], 1300)
        self.assertAlmostEqual(row['realised_net_value'], (1200 - 1100) + (700 - 2000))
        self.assertAlmostEqual(row['unallocated_cost_on_charge_offs'], 200)
        self.assertAlmostEqual(row['expected_loss'], .6 * (.1 * 1000 + .2 * 2000))
        self.assertAlmostEqual(row['expected_net_value'], .9 * 160 + .8 * 320 - 300)
        total = summarise([row], [1299])
        self.assertAlmostEqual(total['realised_loss_rate'], .65)
        self.assertAlmostEqual(total['repaid_cash_share'], 1200 / 1260)
        self.assertEqual(total['months_realised_loss_over_limit'], 1)

    def test_recorded_loss_rate_is_recovered(self):
        # Charged-off loans return 30% plus 5% recoveries less a 20% collection fee.
        everyone = self.result['test_2015']['published_probabilities']['all_candidates']
        self.assertAlmostEqual(everyone['realised_loss_rate'], 1 - .34, places=5)
        self.assertAlmostEqual(everyone['repaid_cash_share'], 1, places=6)

    def test_selection_error_is_detected_and_reduced(self):
        test = self.result['test_2015']
        published = test['published_probabilities']['optimiser']
        adjusted = test['adjusted_probabilities']['optimiser']
        pool = test['published_probabilities']['all_candidates']

        def gap(row):
            return row['observed_rate_capital_weighted'] - row['predicted_rate_capital_weighted']
        self.assertLess(abs(gap(pool)), .02)
        self.assertGreater(gap(published), .04)
        self.assertGreater(self.result['multiplier_from_validation'], 1.2)
        self.assertLess(abs(gap(adjusted)), gap(published))

    def test_price_bands_expose_the_omitted_signal(self):
        bands = self.result['test_price_bands']
        self.assertEqual(sum(b['loans'] for b in bands), 1800)
        gaps = [b['observed'] - b['predicted'] for b in bands]
        self.assertGreater(gaps[-1], gaps[0] + .05)

    def test_broken_payment_identity_stops_the_run(self):
        from credit_risk.backtest import load_pools
        from credit_risk import backtest
        broken = [dict(r, total_pymnt=0) for r in self.rows[:50]]
        _, problems = load_pool('2015-01', broken, self.saved)
        self.assertEqual(problems['payment_components_disagree'], 50)
        original = backtest.sample_pools
        self.addCleanup(setattr, backtest, 'sample_pools', original)
        backtest.sample_pools = lambda *_: ({'2015-01': broken}, {'2015-01': 50})
        with self.assertRaisesRegex(ValueError, 'payment_components_disagree'):
            load_pools(None, self.saved, '2015-01', '2015-01', 50)

    def test_unverified_model_is_refused(self):
        other = self.root / 'other.joblib'
        joblib.dump({}, other)
        with self.assertRaisesRegex(ValueError, 'verified portfolio model'):
            run(self.source, other, self.root)


class ExtendedMetricTests(unittest.TestCase):
    def test_hand_calculated_scores(self):
        scores = extended([0, 0, 1, 1], [.1, .4, .35, .8])
        self.assertAlmostEqual(scores['gini'], .5)
        self.assertAlmostEqual(scores['ks'], .5)
        self.assertAlmostEqual(scores['log_loss'], -np.log([.9, .6, .35, .8]).mean())
        self.assertAlmostEqual(scores['charge_offs_in_riskiest_tenth'], .5)

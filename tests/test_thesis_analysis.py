"""Check the thesis analyses against hand calculations and known patterns."""
import unittest

import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from credit_risk.baselines import preprocessing
from credit_risk.cohort import CATEGORIES, FEATURES
from credit_risk.thesis_analysis import assumed_payoff, describe, loss_frontier, odds_ratios


class ThesisAnalysisTests(unittest.TestCase):
    def table(self, n=2000):
        rng = np.random.default_rng(1)
        data = pd.DataFrame({f: rng.normal(100, 10, n) for f in FEATURES if f not in CATEGORIES})
        for name in CATEGORIES:
            data[name] = rng.choice(['a', 'b'], n)
        data['issue_month'] = rng.choice(['2014-01', '2015-01'], n)
        data['charge_off'] = (rng.random(n) < np.where(data.fico_midpoint < 100, .4, .1)).astype(int)
        return data

    def test_characteristics(self):
        data = self.table()
        data.loc[:9, 'revol_util'] = np.nan
        data.loc[:4, 'emp_length'] = np.nan
        report = describe(data)
        for item in report['numeric'].values():
            self.assertEqual(sum(b['loans'] for b in item['bands']) + item['missing'], len(data))
        self.assertEqual(report['numeric']['revol_util']['missing'], 10)
        self.assertEqual({r['group'] for r in report['categories']['emp_length']}, {'a', 'b', 'Missing'})
        fico = report['numeric']['fico_midpoint']
        self.assertGreater(fico['bands'][0]['rate'], fico['bands'][-1]['rate'])
        self.assertLess(fico['roc_auc'], .4)
        self.assertLess(fico['standardised_mean_difference'], -.3)
        self.assertEqual(sum(c['loans'] for c in report['income_by_debt_burden']), len(data))

    def test_repeated_values_still_cover_every_loan(self):
        data = self.table()
        data['pub_rec'] = np.where(np.arange(len(data)) % 10 == 0, 1., 0.)
        bands = describe(data)['numeric']['pub_rec']['bands']
        self.assertEqual(sum(b['loans'] for b in bands), len(data))

    def test_odds_ratios_name_the_right_field(self):
        data = self.table()
        pipe = make_pipeline(preprocessing(), LogisticRegression(max_iter=1000)).fit(data[list(FEATURES)], data.charge_off)
        ratios = odds_ratios({'pipeline': pipe})
        self.assertEqual(min(ratios, key=ratios.get), 'numeric__fico_midpoint')
        self.assertLess(ratios['numeric__fico_midpoint'], .7)

    def test_payoff_matches_worked_example(self):
        pool = dict(principal=np.array([5000., 5000.]), instalment=np.array([185., 185.]),
                    charged=np.array([False, True]))
        self.assertAlmostEqual(assumed_payoff(pool, np.array([True, True])), 1160 - 3000)
        self.assertAlmostEqual(assumed_payoff(pool, np.array([True, False])), 1160)

    def test_tighter_loss_limit_cannot_raise_expected_value(self):
        rng = np.random.default_rng(2)
        a = rng.integers(20, 200, 60) * 100.
        p = rng.uniform(.02, .3, 60)
        pool = dict(principal=a, instalment=a * (1.15 + p) / 36, probability=p,
                    charged=rng.random(60) < p, received=a)
        rows = loss_frontier([pool])
        values = [r['expected_net_value'] for r in rows]
        self.assertTrue(all(x <= y * 1.0002 for x, y in zip(values, values[1:])))
        full = rows[-1]['expected_loss']
        for row in rows:
            self.assertLessEqual(row['expected_loss'], row['limit_share_of_unconstrained_loss'] * full * 1.001 + 1)


if __name__ == '__main__':
    unittest.main()

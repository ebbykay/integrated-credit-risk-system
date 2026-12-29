"""Check the loss distribution against closed forms and a known simulated correlation."""
import json
import unittest
from pathlib import Path

import numpy as np
from scipy.stats import norm

from credit_risk import risk
from credit_risk.verify import compare

REPORTS = Path(__file__).resolve().parents[1] / 'reports'


class RiskTests(unittest.TestCase):
    def test_correlation_recovers_known_value(self):
        rng = np.random.default_rng(1)
        for true in (.02, .1):
            chance = risk.conditional(.15, true, rng.standard_normal(4000))
            defaults = rng.binomial(2000, chance)
            self.assertAlmostEqual(risk.asset_correlation(np.full(4000, 2000), defaults), true, delta=.1 * true)
        self.assertEqual(risk.asset_correlation([1000, 1000], [150, 150]), 0)

    def test_independent_losses_match_closed_form(self):
        p, loss = np.array([.05, .2, .4] * 40), np.array([600., 1200., 300.] * 40)
        _, losses, values = risk.simulate(p, loss, np.full(120, 100.), 0)
        sd = np.sqrt((p * (1 - p) * loss ** 2).sum())
        self.assertAlmostEqual(losses.mean() / (p * loss).sum(), 1, delta=.01)
        self.assertAlmostEqual(losses.std() / sd, 1, delta=.02)
        self.assertAlmostEqual(values.mean() / ((1 - p) * 100 - p * loss).sum(), 1, delta=.02)

    def test_correlated_tail_approaches_large_pool_limit(self):
        counts, _, _ = risk.simulate(np.full(3000, .1), np.ones(3000), np.zeros(3000), .05)
        limit = norm.cdf((norm.ppf(.1) + np.sqrt(.05) * norm.ppf(.99)) / np.sqrt(.95))
        self.assertAlmostEqual(np.quantile(counts, .99) / 3000 / limit, 1, delta=.04)

    def test_basel_correlation_bounds(self):
        self.assertAlmostEqual(risk.basel_other_retail(0), .16)
        self.assertAlmostEqual(risk.basel_other_retail(1), .03)

    def test_score_doubles_odds_every_twenty_points(self):
        self.assertAlmostEqual(float(risk.score(1 / 11)), 600)
        self.assertAlmostEqual(float(risk.score(1 / 21)), 620)

    def test_committed_report_and_expansion(self):
        saved = json.loads((REPORTS / 'credit_risk_engine.json').read_text())
        compare(saved, json.loads(json.dumps(risk.analyse(REPORTS))), 'credit risk engine')
        selection = json.loads((REPORTS / 'selection_risk_2015.json').read_text())['policies']['base']
        self.assertEqual(saved['portfolio']['observed_charge_offs'], selection['observed_charge_offs'])
        self.assertAlmostEqual(saved['stress'][0]['expected_net_value'], selection['expected_net_value'], delta=2000)
        grades = saved['grades_2015']
        self.assertEqual(sum(g['loans'] for g in grades), 282787)
        observed = [g['observed'] for g in grades]
        self.assertEqual(observed, sorted(observed))


if __name__ == '__main__':
    unittest.main()

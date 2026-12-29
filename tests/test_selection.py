"""Recompute the published selection findings and check the break-even algebra."""
import json
import unittest
from pathlib import Path

from credit_risk.selection import analyse, break_even, value_at
from credit_risk.verify import compare

REPORTS = Path(__file__).resolve().parents[1] / 'reports'


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = analyse(REPORTS)

    def test_committed_report_is_current(self):
        published = json.loads((REPORTS / 'selection_risk_2015.json').read_text())
        compare(published, json.loads(json.dumps(self.result)), 'selection')

    def test_identical_loans_have_exact_break_even(self):
        # Ten loans of 1,000 repaying 1,300 with a 10% cost: surplus 200, adverse loss 600.
        capital, p = 10000, .1
        loss = .6 * p * capital
        value = 10 * ((1 - p) * 200 - p * 600)
        self.assertAlmostEqual(break_even(capital, loss, value, .6), 200 / 800)
        self.assertAlmostEqual(value_at(p, capital, loss, value, .6), value)
        self.assertAlmostEqual(value_at(.25, capital, loss, value, .6), 0)

    def test_policy_totals_match_the_portfolio_report(self):
        base = self.result['policies']['base']
        self.assertEqual((base['loans'], base['observed_charge_offs']), (2934, 551))
        self.assertAlmostEqual(base['expected_loss'], 2749157, delta=1)
        self.assertEqual(base['months_loss_limit_binding'], 0)
        for row in self.result['policies'].values():
            low, high = row['gap_95pct']
            self.assertLess(low, row['gap'])
            self.assertLess(row['gap'], high)

    def test_constant_baseline_matches_direct_calculation(self):
        audit = json.loads((REPORTS / 'full_file_audit_2026_11_21.json').read_text())
        test, dev = [audit['partitions'][k] for k in ('test', 'development')]
        prior = dev['Charged Off'] / sum(dev.values())
        direct = (test['Charged Off'] * (1 - prior) ** 2 + test['Fully Paid'] * prior ** 2) / sum(test.values())
        self.assertAlmostEqual(self.result['classification']['constant_brier'], direct, places=12)

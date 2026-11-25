import unittest
from pathlib import Path

from credit_risk.review import review


REPORT = Path(__file__).resolve().parents[1] / 'reports/monthly_portfolios_2015.json'


class ReviewTests(unittest.TestCase):
    def test_annual_counts_and_changes(self):
        result = review(REPORT, 'base', 'tighter_loss_limit')
        rows = [line.split() for line in result.splitlines()]
        self.assertIn(['Loans', 'funded', '2,934', '2,329', '-605'], rows)
        self.assertIn(['Observed', 'charge-offs', '551', '411', '-140'], rows)

    def test_month_and_invalid_selection(self):
        result = review(REPORT, 'base', 'base', '2015-01')
        self.assertIn('Loans funded', result)
        self.assertIn(['Loans', 'funded', '239', '239', '+0'], [r.split() for r in result.splitlines()])
        for scenario, month in [('missing', None), ('base', '2014-12')]:
            with self.assertRaises(ValueError):
                review(REPORT, 'base', scenario, month)

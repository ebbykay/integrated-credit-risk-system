"""The functional checks promised in Table 7 of the methodology chapter."""
import unittest
from collections import Counter

import numpy as np

from credit_risk.cohort import CATEGORIES, NUMERIC, transform
from credit_risk.portfolio import allocate


class FunctionalChecks(unittest.TestCase):
    def test_worked_example(self):
        mask, result = allocate([5000.], [185.], [.12], budget_share=1.)
        self.assertTrue(mask[0])
        self.assertAlmostEqual(result['portfolio']['expected_loss'], 360)
        self.assertAlmostEqual(result['portfolio']['expected_net_value'], 660.8)

    def test_payments_after_issue_cannot_change_the_inputs(self):
        row = dict.fromkeys(NUMERIC + CATEGORIES, '1')
        row.update(fico_range_low='650', fico_range_high='654', earliest_cr_line='Dec-2000')
        later = dict(row, total_pymnt='9999', recoveries='500', out_prncp='0', last_fico_range_high='500')
        self.assertEqual(transform(row, '2012-01', Counter()), transform(later, '2012-01', Counter()))

    def test_a_missing_field_stops_the_run(self):
        row = dict.fromkeys(NUMERIC + CATEGORIES, '1')
        row.update(fico_range_low='650', fico_range_high='654', earliest_cr_line='Dec-2000')
        del row['annual_inc']
        with self.assertRaises(KeyError):
            transform(row, '2012-01', Counter())

    def test_limits_and_repeats(self):
        rng = np.random.default_rng(3)
        a = rng.integers(20, 200, 40) * 100.
        p = rng.uniform(.02, .25, 40)
        m = a * (1.15 + p) / 36
        mask, _ = allocate(a, m, p, budget_share=0.)
        self.assertEqual(mask.sum(), 0)
        for name, shares in (('budget_share', (.1, .25, .5)), ('loss_share', (.02, .05, .1))):
            values = [allocate(a, m, p, **{name: s})[1]['portfolio']['expected_net_value'] for s in shares]
            self.assertTrue(all(x <= y * 1.0002 for x, y in zip(values, values[1:])))
        first, second = allocate(a, m, p), allocate(a, m, p)
        self.assertTrue((first[0] == second[0]).all())


if __name__ == '__main__':
    unittest.main()

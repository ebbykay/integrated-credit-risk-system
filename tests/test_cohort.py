import unittest
from collections import Counter
from credit_risk.cohort import FEATURES, NUMERIC, CATEGORIES, transform


class FeatureTests(unittest.TestCase):
    def test_derivations_and_input_boundary(self):
        row = dict.fromkeys(NUMERIC + CATEGORIES, '1')
        row.update(fico_range_low='650', fico_range_high='654', earliest_cr_line='Dec-2000',
                   loan_status='Charged Off', recoveries='100', int_rate='18')
        result = transform(row, '2012-01', Counter())
        self.assertEqual(set(result), set(FEATURES))
        self.assertEqual(result['fico_midpoint'], 652)
        self.assertEqual(result['credit_age_months'], 133)
        row.update(fico_range_low='999', earliest_cr_line='Feb-2012', annual_inc='inf')
        counts = Counter()
        result = transform(row, '2012-01', counts)
        self.assertIsNone(result['annual_inc'])
        self.assertEqual(counts, {'fico_midpoint': 1, 'credit_age_months': 1, 'annual_inc': 1})

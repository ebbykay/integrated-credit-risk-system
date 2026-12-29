"""Outcome measurement on hand-built loans and on a synthetic source file."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from credit_risk import outcomes, vintage
from credit_risk.audit import audit
from tests.synthetic import ALL_MONTHS, synthetic_loans, write_source


def loan(issued, last, charged=True, status=None, **changes):
    """A $3,600 loan at $110 a month. Payments up to the last date are half principal."""
    age = (int(last[4:]) - int(issued[4:])) * 12 + vintage_month(last) - vintage_month(issued) if last else 0
    paid = 110 * age if charged else 110 * 36
    row = dict(issue_d=issued, last_pymnt_d=last, term=' 36 months', application_type='Individual',
               loan_status=status or ('Charged Off' if charged else 'Fully Paid'), loan_amnt=3600,
               funded_amnt=3600, installment=110, total_rec_prncp=paid / 2 if charged else 3600,
               total_rec_int=paid / 2 if charged else paid - 3600, total_rec_late_fee=0,
               recoveries=100 if charged and last else 0, collection_recovery_fee=20 if charged and last else 0)
    row['total_pymnt'] = paid + row['recoveries']
    return dict(row, **changes)


def vintage_month(text):
    return 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split().index(text[:3])


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def read(self, rows):
        path = self.root / 'loans.csv.gz'
        write_source(path, rows)
        return outcomes.read_loans(path, chunk=2)

    def test_components_by_hand(self):
        rows = [loan('Jan-2013', 'Nov-2013'), loan('Jan-2013', ''), loan('Jan-2013', 'Jan-2015', charged=False),
                loan('Jan-2013', 'Mar-2013', term=' 60 months'), loan('Jan-2016', 'Mar-2016'),
                loan('Jan-2013', 'Mar-2013', application_type='Joint App')]
        data = self.read(rows)
        self.assertEqual(data.age.tolist(), [10, 0, 24])
        result = outcomes.severity(data)
        # Ten payments of 110 repay 550 of principal. The second loan repaid nothing.
        exposure = 3600 - 550 + 3600
        self.assertAlmostEqual(result['exposure_share'], exposure / 7200)
        self.assertAlmostEqual(result['loss_given_default'], 1 - 80 / exposure)
        self.assertAlmostEqual(result['principal_loss_rate'], (exposure - 80) / 7200)
        self.assertAlmostEqual(result['cash_loss_rate'], (7200 - 1100 - 80) / 7200)
        self.assertAlmostEqual(result['exposure_share'] * result['loss_given_default'], result['principal_loss_rate'])
        repaid = outcomes.repayment(data)
        self.assertAlmostEqual(repaid['share_of_contractual_payments'], 1)
        self.assertEqual(repaid['repaid_three_or_more_months_early'], 1)

    def test_late_recovery_dates_fail_the_timing_check(self):
        good = self.read([loan('Jan-2013', 'Nov-2013') for _ in range(4)])
        self.assertEqual(outcomes.timing(good)['agree_within_2_months'], 1)
        late = self.read([loan('Jan-2013', 'Nov-2013', last_pymnt_d='Nov-2014') for _ in range(4)])
        self.assertEqual(outcomes.timing(late)['agree_within_2_months'], 0)
        impossible = self.read([loan('Jan-2013', 'Nov-2013', last_pymnt_d='Nov-2012')])
        self.assertEqual(outcomes.timing(impossible)['undated'], 1)

    def test_only_outcomes_known_at_the_origin_count(self):
        data = self.read([loan('Jan-2013', 'Jul-2013'), loan('Jan-2013', 'Dec-2013'),
                          loan('Jan-2013', 'Dec-2013', charged=False), loan('Jan-2013', 'Jan-2016', charged=False)])
        known = outcomes.known_by(data, '2013-12', 5)
        self.assertEqual((known['outcome_known'], known['charge_off_share_among_known']), (.5, .5))
        self.assertEqual(outcomes.known_by(data, '2013-12', 6)['charge_off_share_among_known'], 0)
        self.assertEqual(outcomes.known_by(data, '2014-05', 5)['outcome_known'], .75)

    def test_vintage_counts_follow_each_loan(self):
        data = self.read([loan('Jan-2013', 'Mar-2013'), loan('Jan-2013', 'Apr-2013', charged=False),
                          loan('Feb-2013', ''), loan('Feb-2013', 'Mar-2013', status='Current')])
        table = outcomes.triangle(data)
        self.assertEqual(table['2013-01'], dict(loans=2, charged=[0, 0, 1], repaid=[0, 0, 0, 1],
                                                other_status=0, undated=0))
        self.assertEqual((table['2013-02']['charged'], table['2013-02']['other_status']), ([1], 1))
        months, at_risk, default = vintage.matrices(table)
        # Last payment at age 2 means the instalment due at age 3 was missed.
        self.assertEqual(at_risk[0].tolist(), [0, 2, 2, 2, 0])
        self.assertEqual(default[0].tolist(), [0, 0, 0, 1, 0])
        series = {r['month']: (r['at_risk'], r['defaults']) for r in vintage.calendar(table)}
        self.assertEqual(series, {'2013-02': (2, 0), '2013-03': (3, 1), '2013-04': (2, 1)})
        self.assertEqual(vintage.curves(table)['2013']['final'], .5)

    def test_index_removes_the_effect_of_loan_age(self):
        # The same age pattern in every cohort gives a flat index despite a changing raw rate.
        row = dict(loans=1000, charged=[0, 5, 20, 40, 10], repaid=[0] * 12 + [925], other_status=0, undated=0)
        table = {f'{2012 + i // 12}-{i % 12 + 1:02d}': row for i in range(30)}
        series = vintage.calendar(table)
        raw = [r['defaults'] / r['at_risk'] for r in series]
        self.assertGreater(max(raw), 2 * (min(raw) + 1e-3))
        np.testing.assert_allclose([r['index'] for r in series if r['index'] is not None], 1)

    def test_synthetic_source_end_to_end(self):
        path, reports = self.root / 'source.csv.gz', self.root / 'reports'
        reports.mkdir()
        write_source(path, synthetic_loans(20, ALL_MONTHS))
        manifest = reports / 'full_file_audit_2026_11_21.json'
        manifest.write_text(json.dumps(audit(path)))
        result = outcomes.run(path, reports)
        self.assertAlmostEqual(result['severity']['test']['loss_given_default'], 1 - .04 / .7, places=3)
        self.assertNotIn('NaN', json.dumps(result))
        report = vintage.analyse(result)
        self.assertTrue(report['gates']['checks']['default_dates_agree_with_payments']['passed'])
        self.assertFalse(report['gates']['forecasting_feasible'])  # Too few loans at risk.
        manifest.write_text(json.dumps({**json.loads(manifest.read_text()), 'partitions': {}}))
        with self.assertRaisesRegex(ValueError, 'disagree'):
            outcomes.run(path, reports)


if __name__ == '__main__':
    unittest.main()

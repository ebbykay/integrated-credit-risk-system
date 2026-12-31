import unittest

from credit_risk.measured_rates import confirm_published, measured


class MeasuredRatesTests(unittest.TestCase):
    def test_only_earlier_loans_set_the_rates(self):
        outcomes = {'severity': {'before_2015': {'cash_loss_rate': .36}, 'test': {'cash_loss_rate': .9}},
                    'repayment': {'before_2015': {'share_of_contractual_payments': .97},
                                  'test': {'share_of_contractual_payments': .5}}}
        self.assertEqual(measured(outcomes), {'loss_rate': .36, 'repaid_share': .97})

    def test_a_changed_original_policy_stops_the_run(self):
        monthly = {'2015-01': {'base': {'portfolio': {'count': 2, 'capital': 100., 'expected_net_value': 9.}}}}
        row = dict(loans=2, capital=100., expected_net_value=9.)
        confirm_published([row], monthly)
        for change in ({'loans': 3}, {'capital': 101.}, {'expected_net_value': 9.1}):
            with self.assertRaisesRegex(ValueError, '2015-01'):
                confirm_published([dict(row, **change)], monthly)
        with self.assertRaises(ValueError):
            confirm_published([], monthly)


if __name__ == '__main__':
    unittest.main()

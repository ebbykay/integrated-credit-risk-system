import unittest

import numpy as np
from scipy.special import expit

from credit_risk.backtest import monthly_outcomes, summarise
from credit_risk.correction import PREVIOUS, VARIANTS, WINDOWS, compare, decide, selection_shift, shifted
from credit_risk.rate_experiment import gap

POLICY = dict(loss_rate=.6, repaid_share=1.)


def pool(rng, bias, size=400):
    """Loans whose true log-odds exceed the model's by a known amount."""
    a, odds = rng.integers(20, 400, size) * 100., rng.normal(-2, .6, size)
    charged = rng.random(size) < expit(odds + bias)
    m = a * (1.12 + .6 * expit(odds) + rng.normal(0, .03, size)) / 36
    return dict(principal=a, instalment=m, probability=expit(odds), charged=charged,
                received=np.where(charged, .6 * a, 36 * m))


class CorrectionTests(unittest.TestCase):
    def test_known_bias_is_recovered(self):
        rng = np.random.default_rng(1)
        pools = [pool(rng, .5, 2000) for _ in range(6)]
        self.assertAlmostEqual(selection_shift(pools, **POLICY), .5, delta=.15)
        moved = shifted(pools, .5)[0]['probability']
        np.testing.assert_allclose(moved, expit(np.log(pools[0]['probability'] / (1 - pools[0]['probability'])) + .5))

    def test_shift_closes_most_of_the_gap_on_later_loans(self):
        rng = np.random.default_rng(4)
        earlier, later = [[pool(rng, .5, 1500) for _ in range(6)] for _ in range(2)]

        def error(pools):
            totals, limits = monthly_outcomes(pools, **POLICY)
            return gap(summarise(totals['optimiser'], limits))
        self.assertGreater(error(later), .035)
        self.assertLess(abs(error(shifted(later, selection_shift(earlier, **POLICY)))), .03)

    def test_each_window_is_corrected_from_the_one_before(self):
        self.assertEqual(PREVIOUS, {'validation': 'calibration', 'test': 'validation'})
        for window, earlier in PREVIOUS.items():
            self.assertLess(WINDOWS[earlier][1], WINDOWS[window][0])

    def test_later_outcomes_cannot_change_the_shift_or_the_2014_rule(self):
        rng = np.random.default_rng(2)
        pools = {w: [pool(rng, .5) for _ in range(3)] for w in WINDOWS}
        policy = {'original': dict.fromkeys(PREVIOUS, POLICY),
                  'measured': dict.fromkeys(PREVIOUS, dict(loss_rate=.4, repaid_share=.97))}
        first, _ = compare({'published': pools, 'with_rate': pools}, policy)
        self.assertEqual(set(first['portfolios']['original']), set(VARIANTS))
        changed = dict(pools, test=[dict(p, charged=~p['charged']) for p in pools['test']])
        second, _ = compare({'published': changed, 'with_rate': changed}, policy)
        self.assertEqual(first['shifts'], second['shifts'])
        self.assertEqual(first['decision_2014'], second['decision_2014'])

    def test_rule_needs_a_smaller_gap_and_no_lower_value(self):
        def book(gap):
            return dict(loans=10, observed_rate_capital_weighted=.1 + gap, predicted_rate_capital_weighted=.1)

        def change(upper, value):
            return dict(selection_gap=dict(interval_95pct=[-.1, upper]), realised_net_value=dict(change=value))
        self.assertTrue(decide(book(.07), book(.01), change(-.01, 5))['supports_correction'])
        for after, upper, value in ((.01, .01, 5), (.01, -.01, -5), (-.09, -.01, 5)):
            self.assertFalse(decide(book(.07), book(after), change(upper, value))['supports_correction'])

    def test_a_shift_needs_both_outcomes(self):
        good = pool(np.random.default_rng(3), 0)
        with self.assertRaisesRegex(ValueError, 'both outcomes'):
            selection_shift([dict(good, charged=np.zeros(400, dtype=bool))], **POLICY)


if __name__ == '__main__':
    unittest.main()

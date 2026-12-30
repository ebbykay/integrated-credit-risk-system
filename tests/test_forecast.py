import json
import unittest
from pathlib import Path

import numpy as np

from credit_risk.forecast import History, evaluate, forecast, hazards, run
from credit_risk.outcomes import month_name, month_number
from credit_risk.vintage import analyse

START = month_number('2008-01')
REPORTS = Path(__file__).parents[1] / 'reports'


def triangle(index, cohorts=96, loans=1000, growth=.04, seed=0):
    """Growing cohorts whose monthly default rate is an age curve times a calendar index."""
    rng, result = np.random.default_rng(seed), {}
    for c in range(cohorts):
        size = int(loans * np.exp(growth * c))
        left, charged, repaid = size, [0] * 37, [0] * 37
        for age in range(1, 37):
            rate = .006 * np.exp(-((age - 14) / 14) ** 2) * index(START + c + age)
            bad = rng.binomial(left, rate)
            charged[age - 1] += int(bad)  # Last payment falls one month earlier.
            good = left - bad if age == 36 else rng.binomial(left - bad, .015)
            repaid[age] += int(good)
            left -= bad + good
        result[month_name(START + c)] = dict(loans=size, charged=charged, repaid=repaid)
    return result


class ForecastTest(unittest.TestCase):
    def test_book_balances(self):
        data = triangle(lambda m: 1, cohorts=6, growth=0)
        h = History(data)
        self.assertTrue((h.repaid >= 0).all())
        self.assertEqual(h.default.sum() + h.repaid.sum(), 6 * 1000)
        for i, row in enumerate(data.values()):
            self.assertEqual(h.repaid[i, 1:37].astype(int).tolist(), row['repaid'][1:])

    def test_unseen_ages_take_the_last_rate(self):
        np.testing.assert_allclose(hazards(np.array([0, 2, 3, 0]), np.array([0, 100, 100, 0])), [0, .02, .03, .03])

    def test_forecast_ignores_everything_after_the_known_month(self):
        data = triangle(lambda m: 1)
        history, origin, lag = History(data), START + 60, 5
        before = forecast(history, origin, 3, lag)
        later = history.month > origin - lag + 1
        history.default[later] = 7
        history.at_risk[later] = 11
        history.repaid[later] = 5
        self.assertEqual(before, forecast(history, origin, 3, lag))

    def test_gain_over_age_alone_is_large_only_with_a_calendar_pattern(self):
        def gain(index):
            result, _ = evaluate(History(triangle(index)), START + 122, 3, 5)
            error = result['mean_absolute_error']
            return 1 - error['autoregression'] / error['age_only']
        self.assertGreater(gain(lambda m: np.exp(.5 * np.sin(2 * np.pi * (m - START) / 60))), .2)
        self.assertLess(gain(lambda m: 1), .1)

    def test_committed_results_can_be_regenerated(self):
        def same(a, b):
            if isinstance(a, dict):
                self.assertEqual(a.keys(), b.keys())
                for key in a:
                    same(a[key], b[key])
            elif isinstance(a, list):
                self.assertEqual(len(a), len(b))
                for x, y in zip(a, b):
                    same(x, y)
            elif isinstance(a, float):
                self.assertAlmostEqual(a, b, places=9)
            else:
                self.assertEqual(a, b)
        outcomes, vintage, result = [json.loads((REPORTS / f'{n}.json').read_text())
                                     for n in ('loan_outcomes', 'vintage', 'forecast')]
        same(vintage, analyse(outcomes))
        same(result, run(outcomes))


if __name__ == '__main__':
    unittest.main()

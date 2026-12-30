import unittest

import numpy as np

from credit_risk.forecast import History, evaluate, forecast, hazards
from credit_risk.outcomes import month_name, month_number

START = month_number('2008-01')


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

    def test_calendar_pattern_improves_on_age_alone_only_when_there_is_one(self):
        wave = lambda m: np.exp(.5 * np.sin(2 * np.pi * (m - START) / 60))
        moving, _ = evaluate(History(triangle(wave)), START + 122, 3, 5)
        self.assertLess(moving['change_in_error']['autoregression']['age_only']['interval_95pct'][1], 0)
        steady, _ = evaluate(History(triangle(lambda m: 1)), START + 122, 3, 5)
        self.assertGreaterEqual(steady['change_in_error']['autoregression']['age_only']['interval_95pct'][1], 0)


if __name__ == '__main__':
    unittest.main()

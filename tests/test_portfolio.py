"""Compare binary selections against independent exhaustive enumeration."""
import itertools
import unittest
from credit_risk.portfolio import allocate


class PortfolioTests(unittest.TestCase):
    def test_exhaustive(self):
        amounts = [100, 110, 70, 60, 80]
        payments = [4.5, 5, 3.2, 3, 4]
        probabilities = [.01, .4, .12, .15, .28]
        for risk_share in (0, .03, .1, 1):
            budget = sum(amounts) * .55
            best = 0
            for subset in itertools.product([0, 1], repeat=len(amounts)):
                cost = loss = value = 0
                for take, a, m, p in zip(subset, amounts, payments, probabilities):
                    if take:
                        cost += a
                        loss += .6 * p * a
                        value += (1-p)*(36*m-1.1*a) - .6*p*a
                if cost <= budget and loss <= risk_share*budget:
                    best = max(best, value)
            _, report = allocate(amounts, payments, probabilities, .55, risk_share)
            self.assertAlmostEqual(report['portfolio']['expected_net_value'], best)

    def test_invalid_probabilities(self):
        for value in (-.1, 1.1, float('nan')):
            with self.assertRaises(ValueError):
                allocate([100], [4], [value])

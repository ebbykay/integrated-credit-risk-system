"""Check the review's limit search against independent whole-loan enumeration."""
import itertools
import json
from pathlib import Path
import random
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which('node'), 'Node runs the offline review')
class RiskReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Path(__file__).resolve().parents[1] / 'app'
        cls.script = '\n'.join((app / name).read_text(encoding='utf-8')
                               for name in ('planner.js', 'review.js'))

    def test_lowest_feasible_limit_in_cents(self):
        rng = random.Random(42)
        cases = []
        for retain in (1, 70, 90, 100):
            for _ in range(10):
                rows = [[rng.randrange(100, 3000), rng.randrange(25, 125), rng.uniform(.01, .5)]
                        for _ in range(8)]
                cases.append([rows, rng.randrange(500, 8000), rng.randrange(10, 800), retain])
        cases.extend([
            [[[1000, 40, .101001]], 1000, 100, 100],
            [[[1000, 40, .101001]], 1000, 0, 90],
            [[[1000, 20, .01]], 1000, 200, 90],
            [[[1000, 50, .02]], 0, 100, 90],
        ])
        code = self.script + """
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(([rows, budget, limit, retain]) =>
    seekLimit(rows.map(row => candidate(...row)), budget, limit, retain))));
"""
        results = json.loads(subprocess.check_output(['node', '-e', code],
                                                     input=json.dumps(cases), text=True))
        self.assertEqual(len(results), len(cases))
        for (rows, budget, limit, retain), review in zip(cases, results):
            feasible = []
            for subset in itertools.product([False, True], repeat=len(rows)):
                chosen = [row for row, take in zip(rows, subset) if take]
                capital = sum(a for a, _, _ in chosen)
                loss = sum(a * p * .6 for a, _, p in chosen)
                value = sum((1 - p) * (36 * payment - a * 1.1) - a * p * .6
                            for a, payment, p in chosen)
                if capital <= budget and loss <= limit:
                    feasible.append((loss, value))
            best = max(value for _, value in feasible)
            self.assertAlmostEqual(review['current']['value'], best)
            if not best:
                self.assertEqual(review['cap'], limit)
                self.assertEqual(review['proposed']['mask'], 0)
                continue
            target = best * (retain / 100)
            cap = review['cap']
            self.assertLessEqual(cap, limit)
            self.assertLessEqual(review['proposed']['loss'], cap)
            self.assertGreaterEqual(review['proposed']['value'], target)
            self.assertAlmostEqual(review['proposed']['value'],
                                   max(value for loss, value in feasible if loss <= cap))
            previous_cent = (round(cap * 100) - 1) / 100
            self.assertFalse(any(loss <= previous_cent and value >= target
                                 for loss, value in feasible))

    def test_invalid_targets_are_rejected(self):
        code = self.script + """
const assert = require('node:assert/strict');
for (const target of [0, 101, 90.5, NaN, Infinity]) {
    assert.throws(() => seekLimit([], 100, 5, target), RangeError);
}
"""
        subprocess.run(['node', '-e', code], check=True)

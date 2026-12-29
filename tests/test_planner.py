"""Check the offline planner against the research solver on the same terms."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from credit_risk.portfolio import allocate


@unittest.skipUnless(shutil.which('node'), 'Node is needed to execute the browser solver')
class PlannerTests(unittest.TestCase):
    def test_plans_match_research_solver(self):
        source = Path(__file__).resolve().parents[1] / 'app' / 'planner.js'
        script = source.read_text(encoding='utf-8') + """
const loans = [
    candidate(600, 27, .05),
    candidate(500, 22, .10),
    candidate(500, 22, .10),
    candidate(400, 11, .15)
];
const plans = [0, 20, 40, 60, 100].map(limit => optimise(loans, 1000, limit));
console.log(JSON.stringify(plans));
"""
        plans = json.loads(subprocess.check_output(['node', '-e', script], text=True))
        self.assertEqual(len(plans), 5)
        for plan, limit in zip(plans, [0, 20, 40, 60, 100]):
            _, report = allocate([600, 500, 500, 400], [27, 22, 22, 11],
                                 [.05, .10, .10, .15], .5, limit / 1000)
            self.assertLessEqual(plan['capital'], 1000)
            self.assertLessEqual(plan['loss'], limit)
            self.assertAlmostEqual(plan['value'], report['portfolio']['expected_net_value'])
        # A single larger loan gives way to two smaller loans at the loss boundary.
        self.assertEqual([p['mask'] for p in plans], [0, 1, 1, 6, 6])

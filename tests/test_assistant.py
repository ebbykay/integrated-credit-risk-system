"""Exercise the offline assistant against small portfolios with known optima."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which('node'), 'Node runs the offline assistant')
class AssistantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Path(__file__).resolve().parents[1] / 'app'
        scripts = [(app / name).read_text(encoding='utf-8') for name in ('planner.js', 'assistant.js')]
        cls.source = '\n'.join(scripts) + """
const loans = [
    candidate(600, 27, .05),
    candidate(500, 22, .10),
    candidate(500, 22, .10),
    candidate(400, 11, .15)
];
loans.forEach((loan, i) => loan.id = 'Loan ' + (i + 1));
const plan = optimise(loans, 1000, 60);
const context = {loans, budget: 1000, limit: 60, plan};
"""

    def evaluate(self, expression):
        script = self.source + '\nconsole.log(JSON.stringify(' + expression + '));'
        return json.loads(subprocess.check_output(['node', '-e', script], text=True))

    def test_forced_alternatives_and_negative_value(self):
        self.assertEqual(self.evaluate('plan.mask'), 6)
        self.assertEqual(self.evaluate('optimise(loans, 1000, 60, {include: 0}).mask'), 1)
        self.assertEqual(self.evaluate('optimise(loans, 1000, 60, {exclude: 1}).mask'), 1)
        self.assertIn('fits both limits', self.evaluate("answerQuestion(context, 'Why Loan 1?')"))
        self.assertIn('Without Loan 2', self.evaluate("answerQuestion(context, 'Why Loan 2?')"))
        self.assertIn('positive', self.evaluate("answerQuestion(context, 'Explain Loan 4')"))

    def test_preview_preserves_plan_and_rejects_ambiguous_inputs(self):
        output = self.evaluate("""[
            answerQuestion(context, 'What if the budget is $1,000 and the loss limit is $20?'),
            answerQuestion(context, 'budget $0'),
            answerQuestion(context, 'loss limit 10%'),
            answerQuestion(context, 'budget -100'),
            answerQuestion(context, 'Why Demo 1?'),
            context.plan.mask, context.budget, context.limit
        ]""")
        self.assertIn('selects Loan 1.', output[0])
        self.assertIn('selects no loans', output[1])
        self.assertTrue(all('Try' in answer for answer in output[2:4]))
        self.assertIn('current funding table', output[4])
        self.assertEqual(output[5:], [6, 1000, 60])

    def test_ties_and_both_constraints(self):
        output = self.evaluate("""[
            explainLoan({...context, budget: 500, limit: 15}, 0),
            explainLoan({...context, budget: 500, limit: 30, plan: optimise(loans, 500, 30)}, 2)
        ]""")
        self.assertIn('budget by $100.00', output[0])
        self.assertIn('limit by $3.00', output[0])
        self.assertIn('effectively unchanged', output[1])

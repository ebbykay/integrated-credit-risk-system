import json
import unittest

from app.build import build


class DashboardTests(unittest.TestCase):
    def test_embedded_portfolios(self):
        page = build()
        data, _ = json.JSONDecoder().raw_decode(page.split('const data = ', 1)[1])
        self.assertEqual(len(data['models']), 4)
        months = data['months']
        self.assertEqual(len(months), 12)
        self.assertTrue(all(len(rows) == 9 for rows in months.values()))
        for policy, funded, charged in [('base', 2934, 551), ('tighter_loss_limit', 2329, 411)]:
            self.assertEqual(sum(rows[policy]['count'] for rows in months.values()), funded)
            self.assertEqual(sum(rows[policy]['charged'] for rows in months.values()), charged)

    def test_assessment_requires_verified_model(self):
        from pathlib import Path
        self.assertIn('const data = ', build())
        with self.assertRaisesRegex(ValueError, 'verified portfolio model'):
            build(Path(__file__))

"""Run the notebook's workflow on synthetic files, including a rebuild without the model."""
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from sklearn.dummy import DummyClassifier

from credit_risk import comparison, portfolio
from credit_risk.audit import audit, fingerprint
from credit_risk.cohort import export
from credit_risk.private_checks import SOURCE_NAME, find_source, run
from tests.synthetic import ALL_MONTHS, synthetic_loans, write_source


ACTUAL = comparison.candidates
SEED = 3  # Selects sigmoid XGBoost with the widest margin of the seeds tried.


def xgboost_favoured():
    """Reduce the others to constant predictions, since the published run also selected XGBoost."""
    constant = [DummyClassifier(strategy='prior'), DummyClassifier(strategy='prior')]
    return dict.fromkeys(ACTUAL(), constant) | {
        # Fewer trees suit the small synthetic sample.
        'XGBoost': [m.set_params(n_estimators=25) for m in ACTUAL()['XGBoost']]}


class PrivateCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        for module in ('comparison', 'model_decisions', 'rate_experiment'):
            patch = mock.patch(f'credit_risk.{module}.candidates', xgboost_favoured)
            patch.start()
            cls.addClassCleanup(patch.stop)
        cls.reports, cls.drive = cls.root / 'reports', cls.root / 'drive' / 'My folder'
        cls.reports.mkdir()
        cls.drive.mkdir(parents=True)
        source = cls.root / SOURCE_NAME
        write_source(source, synthetic_loans(120, ALL_MONTHS, seed=SEED))
        manifest = cls.reports / 'full_file_audit_2026_11_21.json'
        manifest.write_text(json.dumps(audit(source)))
        cls.expected = json.loads(manifest.read_text())['source']
        table = cls.root / 'cohort.csv.gz'
        export(source, table, manifest)
        comparison.run(table, cls.root / 'original')
        report = json.loads((cls.root / 'original' / 'comparison.json').read_text())
        if (report['selected'], report['models']['XGBoost']['method']) != ('XGBoost', 'sigmoid'):
            raise AssertionError('The fixture must select sigmoid XGBoost, as the published run did')
        shutil.copy(cls.root / 'original' / 'comparison.json', cls.reports / 'four_model_comparison.json')
        cls.model = cls.root / 'original' / 'selected.joblib'
        (cls.reports / 'monthly_portfolios_2015.json').write_text(
            json.dumps(portfolio.run(source, cls.model, manifest)))
        # Kaggle downloads arrive as a zip holding the compressed CSV.
        with zipfile.ZipFile(cls.drive / 'archive.zip', 'w') as archive:
            archive.write(source, 'data/' + SOURCE_NAME)

    def test_rebuilds_model_then_resumes(self):
        work, output = self.root / 'work', self.root / 'results'
        status = run(self.drive.parent, work, output, self.reports)
        self.assertEqual(status['model'], 'rebuilt')
        self.assertTrue(status['model_matches_published'])
        self.assertEqual(status['rebuilt_metrics'], 'match the published report')
        self.assertEqual(set(status['steps'].values()), {'done'})
        self.assertEqual({p.name for p in output.iterdir()},
                         {'outcomes.json', 'portfolio_replay.json', 'rate_experiment.json', 'backtest.json',
                          'evaluation.json', 'measured_rates.json', 'correction.json',
                          'thesis_analysis.json', 'status.json'})
        gaps = json.loads((output / 'outcomes.json').read_text())['timing']['test']['agree_within_2_months']
        self.assertEqual(gaps, 1)
        thesis = json.loads((output / 'thesis_analysis.json').read_text())
        chosen = thesis['calibration_effect_2015']['XGBoost']['sigmoid']
        replay = json.loads((output / 'backtest.json').read_text())['test_2015']['published_probabilities']['optimiser']
        self.assertAlmostEqual(chosen['realised_net_value'], replay['realised_net_value'], 4)
        self.assertEqual(chosen['loans'], replay['loans'])
        follow_up = json.loads((output / 'measured_rates.json').read_text())
        original = json.loads((output / 'backtest.json').read_text())['test_2015']['published_probabilities']
        self.assertEqual(follow_up['test_2015']['original'], original)
        rates = json.loads((output / 'outcomes.json').read_text())
        self.assertEqual(follow_up['assumptions']['measured'], {
            'loss_rate': rates['severity']['before_2015']['cash_loss_rate'],
            'repaid_share': rates['repayment']['before_2015']['share_of_contractual_payments']})
        # Without the shift, the correction must agree with the two earlier reports.
        corrected = json.loads((output / 'correction.json').read_text())['portfolios']
        earlier = json.loads((output / 'rate_experiment.json').read_text())['portfolios']
        for name in ('published', 'with_rate'):
            self.assertEqual(corrected['original'][name]['test']['optimiser'], earlier[name]['test']['optimiser'])
        self.assertEqual(corrected['measured']['published']['test']['optimiser'],
                         follow_up['test_2015']['measured']['optimiser'])
        again = run(self.drive.parent, work, output, self.reports)
        self.assertEqual(set(again['steps'].values()), {'kept from an earlier run'})

    def test_existing_model_is_used_and_failures_are_reported(self):
        drive = self.root / 'other'
        drive.mkdir()
        shutil.copy(self.root / SOURCE_NAME, drive)
        shutil.copy(self.model, drive / 'renamed.joblib')
        reports = self.root / 'changed'
        shutil.copytree(self.reports, reports)
        path = reports / 'four_model_comparison.json'
        value = json.loads(path.read_text())
        value['cohort_sha256'] = 'different'
        path.write_text(json.dumps(value))
        status = run(drive, self.root / 'work2', self.root / 'results2', reports)
        self.assertEqual(status['model'], 'found')
        self.assertIn('Cohort differs', status['steps']['evaluation'])
        self.assertEqual(status['steps']['backtest'], 'done')
        published = json.loads((reports / 'monthly_portfolios_2015.json').read_text())
        published['monthly']['2015-03']['base']['portfolio']['count'] += 1
        (reports / 'monthly_portfolios_2015.json').write_text(json.dumps(published))
        (self.root / 'results2' / 'portfolio_replay.json').unlink()
        status = run(drive, self.root / 'work2', self.root / 'results2', reports)
        self.assertIn('2015-03.base.portfolio.count', status['steps']['portfolio_replay'])

    def test_wrong_file_is_named(self):
        folder = self.root / 'wrong'
        folder.mkdir()
        (folder / SOURCE_NAME).write_bytes(b'not the audited file')
        with self.assertRaisesRegex(FileNotFoundError, r'20 bytes'):
            find_source(folder, self.root, dict(self.expected, sha256='0'))

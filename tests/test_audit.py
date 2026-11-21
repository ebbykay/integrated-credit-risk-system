"""Synthetic fixtures only; no borrower data."""
import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from credit_risk.audit import audit, issue_month, partition
from credit_risk.cli import main


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def source(self, rows, compressed=False):
        path = self.root / ('synthetic.csv.gz' if compressed else 'synthetic.csv')
        opener = gzip.open if compressed else open
        with opener(path, 'wt', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['id', 'issue_d', 'term', 'loan_status', 'application_type'])
            writer.writerows(rows)
        return path

    def test_partition_boundaries(self):
        cases = {'2011-12': None, '2012-01': 'development', '2013-12': 'development',
                 '2014-01': 'calibration', '2014-06': 'calibration',
                 '2014-07': 'validation', '2014-12': 'validation',
                 '2015-01': 'test', '2015-12': 'test', '2016-01': None}
        for month, expected in cases.items():
            self.assertEqual(partition(month), expected)
        self.assertEqual(issue_month(' Jan-2012 '), '2012-01')
        for invalid in ('Foo-2012', 'Jan-12', '2012-01', '', 'Jan-0000'):
            self.assertIsNone(issue_month(invalid))

    def test_sample_flow_duplicates_and_unresolved(self):
        rows = [
            ['a', 'Jan-2012', ' 36 months', 'Fully Paid', 'Individual'],
            ['b', 'Jun-2014', '36 months', 'Charged Off', 'Individual'],
            ['c', 'Jul-2014', '36 months', 'Fully Paid', 'Individual'],
            ['d', 'Dec-2015', '36 months', 'Charged Off', 'Individual'],
            ['a', 'Jan-2015', '36 months', 'Fully Paid', 'Individual'],
            ['e', 'Jan-2015', '36 months', 'Current', 'Individual'],
            ['f', 'Jan-2015', '36 months', 'Default', 'Individual'],
            ['g', 'Jan-2015', '36 months', 'Fully Paid', 'Joint App'],
            ['h', 'Jan-2015', '60 months', 'Fully Paid', 'Individual'],
            ['i', 'Jan-2016', '36 months', 'Fully Paid', 'Individual'],
            ['j', 'BAD', '36 months', 'Fully Paid', 'Individual'],
            ['', 'Jan-2015', '36 months', 'Fully Paid', 'Individual'],
            ['Total amount funded in policy code 1: 123', '', '', '', ''],
            ['Loans that do not meet the credit policy', '', '', '', ''],
        ]
        report = audit(self.source(rows))
        flow = report['sample_flow']
        self.assertEqual(report['csv_rows'], 14)
        self.assertEqual(flow['eligible_before_predictor_validation'], 4)
        self.assertEqual(flow['excluded_in_order']['other_status'], 2)
        self.assertEqual(flow['excluded_in_order']['duplicate_id'], 1)
        self.assertEqual(sum(flow['excluded_in_order'].values()) + 4, 14)
        self.assertEqual(report['partitions']['test'], {'Charged Off': 1})
        self.assertEqual(report['missing_counts']['id'], 1)
        self.assertFalse(report['model_ready'])
        self.assertFalse(report['forecasting']['enabled'])
        self.assertIn('duplicate_id', report['data_quality_blockers'])

    def test_gzip_and_csv_agree_except_source_metadata(self):
        rows = [['a', 'Jan-2012', '36 months', 'Fully Paid', 'Individual']]
        plain = audit(self.source(rows))
        zipped = audit(self.source(rows, True))
        for key in plain.keys() - {'source', 'accessed_at_utc'}:
            self.assertEqual(plain[key], zipped[key])
        self.assertEqual(len(plain['source']['sha256']), 64)

    def test_invalid_schema_and_ragged_rows_fail(self):
        path = self.root / 'broken.csv'
        for content in ('', 'id,id\n1,1\n', 'id\n1\n',
                        'id,issue_d,term,loan_status,application_type\na,Jan-2012\n'):
            path.write_text(content)
            with self.assertRaises(ValueError):
                audit(path)

    def test_cli_and_no_overwrite(self):
        rows = [[str(i), date, '36 months', 'Fully Paid', 'Individual']
                for i, date in enumerate(['Jan-2012', 'Jan-2014', 'Jul-2014', 'Jan-2015'])]
        source = self.source(rows)
        output = self.root / 'report.json'
        self.assertEqual(main(['audit', str(source), '--output', str(output)]), 0)
        self.assertEqual(json.loads(output.read_text())['csv_rows'], 4)
        original = source.read_bytes()
        with self.assertRaises(SystemExit):
            main(['audit', str(source), '--output', str(source)])
        with self.assertRaises(SystemExit):
            main(['audit', str(source), '--output', str(output)])
        self.assertEqual(source.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()

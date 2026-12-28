import unittest
from collections import Counter
from credit_risk.cohort import FEATURES, NUMERIC, CATEGORIES, transform


class FeatureTests(unittest.TestCase):
    def test_derivations_and_input_boundary(self):
        row = dict.fromkeys(NUMERIC + CATEGORIES, '1')
        row.update(fico_range_low='650', fico_range_high='654', earliest_cr_line='Dec-2000',
                   loan_status='Charged Off', recoveries='100', int_rate='18')
        result = transform(row, '2012-01', Counter())
        self.assertEqual(set(result), set(FEATURES))
        self.assertEqual(result['fico_midpoint'], 652)
        self.assertEqual(result['credit_age_months'], 133)
        row.update(fico_range_low='999', earliest_cr_line='Feb-2012', annual_inc='inf')
        counts = Counter()
        result = transform(row, '2012-01', counts)
        self.assertIsNone(result['annual_inc'])
        self.assertEqual(counts, {'fico_midpoint': 1, 'credit_age_months': 1, 'annual_inc': 1})

    def test_repeat_export_has_identical_bytes(self):
        import csv
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from credit_risk.audit import fingerprint
        from credit_risk.cohort import export, REQUIRED

        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'loans.csv'
            with source.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=sorted(REQUIRED))
                writer.writeheader()
                writer.writerow(dict(term='36 months', loan_status='Fully Paid',
                                     issue_d='Jan-2015', application_type='Individual'))
            manifest = root / 'audit.json'
            manifest.write_text(json.dumps({
                'complete_scan': True, 'data_quality_blockers': [],
                'source': {'sha256': fingerprint(source)},
                'partitions': {'test': {'Fully Paid': 1}},
            }))
            first, second = root / 'first.csv.gz', root / 'second.csv.gz'
            export(source, first, manifest)
            export(source, second, manifest)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(first.read_bytes()[4:8], bytes(4))

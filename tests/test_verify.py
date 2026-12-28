import unittest
from pathlib import Path

from credit_risk.audit import fingerprint
from credit_risk.cohort import verified_cohort_hash
from credit_risk.verify import compare


class VerificationTests(unittest.TestCase):
    def test_legacy_and_replay_fingerprints(self):
        path = Path(__file__)
        digest = fingerprint(path)
        self.assertEqual(verified_cohort_hash(path, {'cohort_sha256': digest}), digest)
        manifest = {'cohort_sha256': 'old'}
        with self.assertRaises(ValueError):
            verified_cohort_hash(path, manifest)
        manifest['replay_cohort_sha256'] = digest
        self.assertEqual(verified_cohort_hash(path, manifest), digest)

    def test_detects_missing_and_changed_results(self):
        expected = {'base': [239, 0.125]}
        compare(expected, {'base': [239, 0.12500000000001]}, 'monthly')
        for changed in [{}, {'base': [239]}, {'base': [238, 0.125]}, {'base': [239, 0.15]}]:
            with self.assertRaisesRegex(ValueError, 'monthly'):
                compare(expected, changed, 'monthly')

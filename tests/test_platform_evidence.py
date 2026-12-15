from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "poetry-video-publishing" / "scripts"))
from platform_evidence import align_observed_times


class PlatformEvidenceTests(unittest.TestCase):
    def test_aligns_only_observed_times_without_pooling_versions_or_filling_gaps(self):
        curves = {
            "baseline": [{"time_s": 2, "value": 80}, {"time_s": 7, "value": 0}],
            "candidate": [{"time_s": 2, "value": 83}, {"time_s": 5, "value": 64}],
        }
        self.assertEqual(align_observed_times(curves), [
            {"time_s": 2, "values": {"baseline": 80, "candidate": 83},
             "observed": {"baseline": True, "candidate": True}},
            {"time_s": 5, "values": {"baseline": None, "candidate": 64},
             "observed": {"baseline": False, "candidate": True}},
            {"time_s": 7, "values": {"baseline": 0, "candidate": None},
             "observed": {"baseline": True, "candidate": False}},
        ])

    def test_duplicate_timestamp_in_one_version_requires_reconciliation(self):
        with self.assertRaisesRegex(ValueError, "duplicate timestamp"):
            align_observed_times({"candidate": [
                {"time_s": 2, "value": 80}, {"time_s": 2.0, "value": 81},
            ]})


if __name__ == "__main__":
    unittest.main()

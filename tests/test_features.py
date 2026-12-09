import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sample_taxon_features import build_features
import test_evidence


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_evidence.EvidenceTests(methodName="test_exact_states_and_rescue")
        self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.rows = self.fixture.ledger()
        self.metadata = dict(library_id="s", checkpoint="4h", group_id=None, file_id=None, is_control=False)

    def test_exact_counts_overlap_and_abundance(self):
        a, b = build_features(self.rows, self.metadata, "tdpcs", 12, "synthetic")
        self.assertEqual((a["taxid"], a["count_1"], a["count_2"], a["combined_count"], a["union_count"]), ("20", 4, 1, 5, 4))
        self.assertEqual((b["taxid"], b["count_1"], b["count_2"], b["union_count"]), ("30", 0, 2, 2))
        self.assertEqual(a["concordant_count"], 1)
        self.assertAlmostEqual(a["abundance_percent"], 100 / 3)
        self.assertAlmostEqual(b["abundance_fraction"], 1 / 6)
        self.assertEqual(a["denominator"], 12)
        self.assertEqual(a["eligible_reads"], 6)
        self.assertIsNone(a["group_id"])

    def test_ablation_and_empty_candidates(self):
        k = build_features(self.rows, self.metadata, "kraken", 6)
        b = build_features(self.rows, self.metadata, "blast", 6)
        self.assertEqual([r["taxid"] for r in k], ["20"])
        self.assertTrue(all(r["count_1"] == 0 for r in b))
        self.assertEqual(build_features([], self.metadata, "tdpcs", 0), [])
        self.assertEqual(build_features([self.rows[-1]], self.metadata, "tdpcs", 1), [])
        self.assertNotIn("contained", k[0])  # Candidate construction never receives truth.

    def test_invalid_denominators_duplicates_and_optional_na(self):
        with self.assertRaises(ValueError): build_features(self.rows, self.metadata, "tdpcs", 1)
        with self.assertRaises(ValueError): build_features(self.rows + [self.rows[0]], self.metadata, "tdpcs", 7)
        before = build_features(self.rows, self.metadata, "tdpcs", 6)
        self.rows[0]["unused_optional"] = None
        self.assertEqual(build_features(self.rows, self.metadata, "tdpcs", 6), before)


if __name__ == "__main__": unittest.main()

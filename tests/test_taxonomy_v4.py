"""S02R-C01: an incomplete/missing taxonomy must not erase the BLAST arm."""
import json
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from evidence import build_ledger
import test_evidence


class ReviewTaxonomyTests(unittest.TestCase):
    def setUp(self):
        self.f = test_evidence.EvidenceTests(methodName='test_exact_states_and_rescue')
        self.f.setUp(); self.addCleanup(self.f.doCleanups)

    def ledger(self, taxonomy):
        f = self.f
        return build_ledger(f.fa, f.k, f.rep, f.b, f.ids, 'tdpcs', taxonomy)

    def test_merger_rejects_missing_taxonomy_even_with_report_names(self):
        with self.assertRaisesRegex(ValueError, 'taxonomy'):
            self.ledger(None)

    def test_report_cannot_fill_missing_reference_species(self):
        self.f.tax.write_text('taxid,parent_taxid,rank,name\n20,1,S,Species alpha\n')
        with self.assertRaisesRegex(ValueError, '30'):
            self.ledger(self.f.tax)
    def test_kraken_report_cannot_bypass_shared_frozen_taxonomy(self):
        self.f.tax.write_text('taxid,parent_taxid,rank,name\n30,1,S,Species beta\n')
        with self.assertRaisesRegex(ValueError,'20'):
            self.ledger(self.f.tax)

    def test_species_ancestry_must_be_complete_and_ranks_explicit(self):
        self.f.tax.write_text('taxid,parent_taxid,rank,name\n20,1,S,Species alpha\n30,999,S1,Strain beta\n')
        with self.assertRaisesRegex(ValueError, '999'):
            self.ledger(self.f.tax)
        self.f.tax.write_text('taxid,parent_taxid,rank,name\n20,1,S,Species alpha\n30,1,species,Species beta\n1,1,R,root\n')
        with self.assertRaisesRegex(ValueError, 'rank'):
            self.ledger(self.f.tax)

    def test_blast_species_independent_of_kraken_report(self):
        with_report = self.ledger(self.f.tax)
        self.f.rep.write_text('')
        without_report = self.ledger(self.f.tax)
        self.assertEqual(with_report, without_report)
        self.assertEqual(without_report[4]['evidence_state'], 'blast_only')
        self.assertEqual(without_report[4]['blast_species_taxid'], '30')

    def test_verified_higher_rank_and_merged_taxids_remain_explicit(self):
        self.f.tax.write_text('taxid,parent_taxid,rank,name,merged_into\n'
                             '20,1,S,Species alpha,\n30,1,G,Genus beta,\n'
                             '31,20,S1,Strain alpha,\n40,,,,31\n')
        rows = self.ledger(self.f.tax)
        self.assertEqual(rows[4]['blast_search_status'], 'hit')
        self.assertIsNone(rows[4]['blast_species_taxid'])
        self.f.b.write_text('r5\t40\tignored\tacc\t40\t0\t4\t100\t4\t100\n')
        self.assertEqual(self.ledger(self.f.tax)[4]['blast_species_taxid'], '20')


if __name__ == '__main__': unittest.main()

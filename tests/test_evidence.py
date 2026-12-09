import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evidence import build_ledger, read_ledger, write_ledger, descriptive_controls


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tests/.tmp").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / "tests/.tmp"); self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.fa = self.p / "reads.fa"; self.k = self.p / "k.tsv"; self.rep = self.p / "rep.tsv"
        self.b = self.p / "b.tsv"; self.ids = self.p / "ids.csv"; self.tax = self.p / "tax.csv"
        self.fa.write_text("".join(f">r{i}\nACGT\n" for i in range(1, 7)))
        self.k.write_text("".join(f"C\tr{i}\t20\t4\t999:4\n" for i in range(1, 5)) + "U\tr5\t0\t4\t0:4\nU\tr6\t0\t4\t0:4\n")
        self.rep.write_text("0\t0\t0\tS\t20\tSpecies alpha\n0\t0\t0\tS\t30\tSpecies beta\n")
        self.tax.write_text("taxid,parent_taxid,rank,name\n20,1,S,Species alpha\n30,1,S,Species beta\n")
        self.ids.write_text("read_id,blast_queried,selection_reason\n" + "".join(f"r{i},{0 if i==4 else 1},fixture\n" for i in range(1, 7)))
        self.b.write_text("r1\t20\tMISLEADING title\ta\t50\t0\t4\t100\t4\t100\nr2\t30\tOther title\tb\t40\t1e-5\t3\t75\t4\t75\nr5\t30\tOther title\tc\t40\t0\t4\t100\t4\t100\n")

    def ledger(self, arm="tdpcs"):
        return build_ledger(self.fa, self.k, self.rep, self.b, self.ids, arm, self.tax)

    def test_exact_states_and_rescue(self):
        rows = self.ledger()
        self.assertEqual([r["evidence_state"] for r in rows], ["both_agree", "both_disagree", "kraken_only", "kraken_only", "blast_only", "neither"])
        self.assertEqual(rows[4]["blast_species_taxid"], "30")
        self.assertIsNone(rows[2]["blast_bitscore"])
        self.assertEqual(rows[3]["blast_search_status"], "not_queried")
        self.assertEqual(rows[5]["blast_search_status"], "no_hit")
        self.assertEqual(rows[0]["blast_species_name"], "Species alpha")

    def test_reducer_optional_na_and_undefined_values_retain_rows(self):
        rows = self.ledger()
        for row in rows: row["unrelated_optional_na"] = None
        source = self.p / "source.csv"; target = self.p / "target.csv"
        write_ledger(source, rows)
        p = subprocess.run(["Rscript", "--vanilla", str(ROOT / "R/reduce_parameters.R"), str(source), str(target)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        result = read_ledger(target)
        self.assertEqual([r["read_id"] for r in result], [r["read_id"] for r in rows])
        self.assertEqual(result[4]["evidence_state"], "blast_only")
        self.assertIsNone(result[2]["blast_aln_fraction"])
        self.assertTrue(all("unrelated_optional_na" in r for r in result))

    def test_disabled_and_empty_arms(self):
        self.b.write_text("")
        self.ids.write_text("read_id,blast_queried,selection_reason\n" + "".join(f"r{i},0,disabled\n" for i in range(1, 7)))
        rows = self.ledger("kraken")
        self.assertEqual([r["evidence_state"] for r in rows], ["kraken_only"] * 4 + ["neither"] * 2)
        self.assertTrue(all(r["blast_search_status"] == "disabled" for r in rows))
        self.k.write_text(""); self.rep.write_text("")
        self.ids.write_text("read_id,blast_queried,selection_reason\n" + "".join(f"r{i},1,all\n" for i in range(1, 7)))
        self.b.write_text("r5\t30\tignored\ta\t50\t0\t4\t100\t4\t100\n")
        self.assertEqual(self.ledger("blast")[4]["evidence_state"], "blast_only")
        self.fa.write_text(""); self.b.write_text(""); self.ids.write_text("read_id,blast_queried,selection_reason\n")
        self.assertEqual(self.ledger("blast"), [])

    def test_failures_never_become_no_hits(self):
        self.b.write_text("malformed\n")
        with self.assertRaises(ValueError): self.ledger()
        self.b.write_text("r4\t20\tname\ta\t50\t0\t4\t100\t4\t100\n")
        with self.assertRaises(ValueError): self.ledger()

    def test_tied_conflicting_hits_stay_unresolved(self):
        self.b.write_text("r5\t20\talpha\ta\t50\t0\t4\t100\t4\t100\nr5\t30\tbeta\tb\t50\t0\t4\t100\t4\t100\n")
        row = self.ledger()[4]
        self.assertEqual(row["blast_raw_taxids"], "20;30")
        self.assertIsNone(row["blast_species_taxid"])
        self.assertEqual(row["evidence_state"], "neither")

    def test_controls_are_descriptive_and_counts_are_unique(self):
        rows = self.ledger()
        result = descriptive_controls(rows, rows, 12, 6)
        self.assertEqual(result[0]["control_count"], 4)
        self.assertEqual(result[1]["sample_count"], 2)
        self.assertNotIn("noise_rate", result[0])
        with self.assertRaises(ValueError): descriptive_controls(rows, rows, 1, 6)


if __name__ == "__main__": unittest.main()

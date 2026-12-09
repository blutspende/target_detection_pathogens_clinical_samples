import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from kraken_selection import Taxonomy, parse_kraken_records, select_query, read_fasta


class SelectionTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "tests/.tmp").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix="selection ' ", dir=ROOT / "tests/.tmp")
        self.addCleanup(self.tmp.cleanup); self.p = Path(self.tmp.name)
        self.fa = self.p / "reads.fa"
        self.ids = ["u", "genus", "species", "sub", "unknown", "intermediate"]
        self.fa.write_text("".join(">" + name + " description\nAC\nGT\n" for name in self.ids))
        self.k = self.p / "kraken.tsv"
        self.k.write_text("U\tu\t0\t4\tA:0 0:4\nC\tgenus\t10\t4\t20:4\nC\tspecies\t20\t4\t10:4\nC\tsub\t21\t4\t0:4\nC\tunknown\t999\t4\t|:| A:4\nC\tintermediate\t30\t4\t20:4\n")
        self.report = self.p / "report.tsv"
        self.report.write_text("0\t0\t0\tG\t10\tGenus name\n0\t0\t0\tS\t20\tSpecies name\n0\t0\t0\tS1\t21\tSpecies name strain\n")
        self.tax = self.p / "taxonomy.csv"
        self.tax.write_text("taxid,parent_taxid,rank,name,merged_into\n10,1,G,Genus name,\n20,10,S,Species name,\n21,20,S1,Species name strain,\n30,10,no rank,Intermediate,\n40,,,Old,20\n")

    def select(self, policy="selected", rank="G"):
        records = select_query(self.fa, self.k, self.report, self.p / "query.fa", self.p / "ids.csv", policy, rank, self.tax)
        return [r["read_id"] for r in records if r["blast_queried"]], records

    def test_assigned_column_not_kmer_and_inclusive_boundary(self):
        ids, records = self.select()
        self.assertEqual(ids, ["u", "genus", "unknown", "intermediate"])
        self.assertEqual(self.select(rank=6)[0], self.ids)
        self.assertEqual(self.select(rank=0)[0], ["u", "unknown"])
        self.assertEqual(records[4]["selection_reason"], "unresolved_rank_include")
        self.assertEqual(list(read_fasta(self.p / "query.fa")), ["u", "unknown"])

    def test_all_disabled_and_kmer_invariance(self):
        self.assertEqual(self.select("all", None)[0], self.ids)
        self.assertEqual(self.select("disabled", None)[0], [])
        original = self.select()[0]
        rows = [line.split("\t") for line in self.k.read_text().splitlines()]
        for row in rows: row[4] = "987654321:100"
        self.k.write_text("\n".join("\t".join(row) for row in rows) + "\n")
        self.assertEqual(self.select()[0], original)

    def test_ancestry_merged_and_cycle(self):
        t = Taxonomy(self.report, self.tax)
        self.assertEqual(t.species("21"), ("20", "Species name"))
        self.assertEqual(t.species("40"), ("20", "Species name"))
        self.assertEqual(t.assignment_rank("30"), "G")
        self.tax.write_text("taxid,parent_taxid,rank,name\n1,2,G,a\n2,1,G,b\n")
        with self.assertRaises(ValueError): Taxonomy(self.report, self.tax)

    def test_invalid_and_empty_sets(self):
        valid = self.k.read_text()
        self.k.write_text(valid + valid.splitlines()[0] + "\n")
        with self.assertRaises(ValueError): self.select()
        self.k.write_text("C\tx\t20\t4\n")
        with self.assertRaises(ValueError): self.select()
        self.k.write_text(valid.replace("\tgenus\t", "\tmissing\t"))
        with self.assertRaises(ValueError): self.select()
        self.k.write_text(""); self.fa.write_text("")
        self.assertEqual(self.select()[0], [])
        self.fa.write_text(">x\nAC\n>x\nGT\n")
        with self.assertRaises(ValueError): read_fasta(self.fa)

    def test_r_cli_with_quoted_paths(self):
        p = subprocess.run(["Rscript", "--vanilla", str(ROOT / "R/extract_unknown_and_shallow_reads.R"), str(self.k),
            str(self.report), str(self.fa), str(self.p / "query.fa"), str(self.p / "ids.csv"), "5", "--taxonomy", str(self.tax)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(list(read_fasta(self.p / "query.fa")), ["u", "genus", "unknown", "intermediate"])


if __name__ == "__main__": unittest.main()

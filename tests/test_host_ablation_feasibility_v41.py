"""Scientific audit gates: primary flags, pool nesting and missing assignments."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from host_ablation_feasibility_v41 import Reader, classification_ids, primary_record, sam_partition


def sam(rid, flag, n=200, cigar=None):
    ref = '*' if flag & 4 else 'chr1'
    cigar = cigar or ('*' if flag & 4 else str(n) + 'M')
    return f'{rid}\t{flag}\t{ref}\t1\t60\t{cigar}\t*\t0\t0\t'.encode() + b'A'*n + b'\t' + b'I'*n + b'\n'


class HostAuditTests(unittest.TestCase):
    def test_primary_flags_and_hardclip(self):
        self.assertIsNone(primary_record(sam('r', 256)))
        self.assertIsNone(primary_record(sam('r', 2048)))
        self.assertEqual(primary_record(sam('r', 4))[1:3], (4, 200))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            primary_record(sam('r', 0, cigar='10H200M'))

    def test_nested_partition_and_exact_boundary(self):
        with tempfile.TemporaryDirectory(dir=self.audit_test_root()) as d:
            root = Path(d)
            m, b = root/'m.sam', root/'b.sam'
            m.write_bytes(sam('host1',0) + sam('host2',4,199) + sam('kept',4) + sam('host1',2048))
            b.write_bytes(sam('host2',0,199) + sam('kept',4))
            r = Reader(root)
            mm, ms, _ = sam_partition(m,r)
            bw, bs, _ = sam_partition(b,r,mm)
            self.assertEqual((ms['primary_reads'],ms['input_ge200'],ms['mapped_ge200']), (3,2,1))
            self.assertEqual((bs['mapped_reads'],bs['mapped_ge200'],bs['unmapped_ge200']), (1,0,1))
            b.write_bytes(sam('host1',4))
            with self.assertRaisesRegex(ValueError, 'not minimap2-unmapped'):
                sam_partition(b,r,mm)
            b.write_bytes(sam('kept',4) + sam('kept',4))
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                sam_partition(b,r,mm)

    def test_classification_gate_nohit_is_not_missing_query(self):
        with tempfile.TemporaryDirectory(dir=self.audit_test_root()) as d:
            root=Path(d); k=root/'k.tsv'; b=root/'b.tsv'; r=Reader(root)
            k.write_bytes(b'U\tkept\t0\t200\t0:166\n')
            self.assertEqual(classification_ids(k,r,{b'kept':200},True)['unique_read_ids'],1)
            b.write_bytes(b'')
            self.assertEqual(classification_ids(b,r,{b'kept':200},False)['unique_read_ids'],0)
            k.write_bytes(b'C\trestored\t9606\t200\t9606:166\n')
            with self.assertRaisesRegex(ValueError,'host-removed'):
                classification_ids(k,r,{b'kept':200},True)
            k.write_bytes(b'')
            with self.assertRaisesRegex(ValueError,'coverage'):
                classification_ids(k,r,{b'kept':200},True)

    @staticmethod
    def audit_test_root():
        # Keep synthetic fixtures inside this checkout, including in fresh clones.
        p = Path(__file__).resolve().parents[1] / 'tests/.tmp'
        p.mkdir(parents=True, exist_ok=True)
        return p


if __name__ == '__main__':
    unittest.main()

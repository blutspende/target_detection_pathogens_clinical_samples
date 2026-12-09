"""Regression: an internally valid ZIP must still fail for omitted attachments."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('delivery', Path(__file__).resolve().parents[1] / 'scripts/supplement_delivery_v41.py')
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)


class DeliveryTests(unittest.TestCase):
    def test_valid_manifest_does_not_hide_missing_declared_attachment(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = root / 'data'
            data.mkdir()
            source = root / 'P3_secondary.tsv'
            source.write_bytes(b'rule\tvalue\nNC4_MIN3\t\nS_POOL\t0\n')
            (data / 'summary.tsv').write_bytes(b'outcome\nNO_ADVANTAGE\n')
            target = root / 'delivery.zip'
            delivery.make_archive(data, target)
            with self.assertRaisesRegex(ValueError, 'Declared attachments missing'):
                delivery.verify_delivery(target, {'P3_secondary.tsv': source})

    def test_lossless_copy_hash_binding_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = root / 'data'
            data.mkdir()
            source = root / 'original.tsv'
            source.write_bytes(b'field\tvalue\r\nempty\t\r\nzero\t0.0000\r\n')
            (data / 'full.tsv').write_bytes(source.read_bytes())
            target = root / 'delivery.zip'
            delivery.make_archive(data, target)
            self.assertEqual(delivery.verify_delivery(target, {'full.tsv': source})['status'], 'PASS')
            with self.assertRaises(FileExistsError):
                delivery.make_archive(data, target)
            source.write_bytes(b'changed\n')
            with self.assertRaisesRegex(ValueError, 'Source hash mismatch'):
                delivery.verify_delivery(target, {'full.tsv': source})

    def test_literal_schema_and_unsafe_member(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / 'source.tsv'
            source.write_text('rule\tvalue\nNC4_MIN3\t\nS_POOL\t0\n')
            schema = delivery.file_schema(source)
            self.assertEqual(schema['headers_in_source_order'], ['rule', 'value'])
            self.assertEqual(schema['rows'], 2)
        for name in ('../escape', '/absolute', 'folder/../escape', 'folder\\escape'):
            with self.assertRaises(ValueError):
                delivery.safe_member(name)


if __name__ == '__main__':
    unittest.main(verbosity=2)

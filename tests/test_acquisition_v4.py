import csv
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from guard_v4 import ROOT
from acquisition_fixture_v4 import make
from fixture_v4 import js, refresh


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp',prefix='acquire space ')
        self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)

    def cli(self):
        return subprocess.run([sys.executable,'-B',str(ROOT/'scripts/tdpcs_v4.py'),'--config',str(self.p/'config.json')],
                              cwd='/',env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,text=True,timeout=120)

    def test_fastq_host_stubs_three_arms_real_models_controls_report(self):
        c=make(self.p);p=self.cli();self.assertEqual(p.returncode,0,p.stderr)
        out=Path(c['output']);lib='SYNTHETIC_d0_c1'
        prep=json.loads((out/'libraries'/lib/'acquisition/preprocessing.json').read_text())
        self.assertEqual((prep['input_reads'],prep['pre_host_reads'],prep['post_host_reads']),(13,11,9))
        self.assertEqual(prep['qc_rejections']['quality'],1);self.assertEqual(prep['qc_rejections']['composition'],1)
        for arm in c['arms']:
            self.assertTrue((out/'arms'/arm/'controls/NC4_MIN3/CALLS.tsv').is_file())
        with (out/'libraries'/lib/'blast/features.csv').open() as f:features=list(csv.DictReader(f))
        self.assertEqual({r['taxid']:int(r['union_count']) for r in features},{'20':4,'30':2})
        self.assertTrue(all(int(r['denominator'])==9 for r in features))

    def test_blast_only_acquisition_needs_no_kraken(self):
        c=make(self.p,('blast',));self.assertNotIn('kraken2',c['acquisition']['tools'])
        p=self.cli();self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual([x.name for x in (Path(c['output'])/'arms').iterdir()],['blast'])

    def test_classifier_failure_has_no_released_calls(self):
        c=make(self.p,('kraken',))
        stub=self.p/'synthetic_tool';stub.write_text(stub.read_text().replace("elif '--report' in a:","elif '--report' in a:\n sys.exit(23)"));refresh(self.p)
        # Tool content changed after model contract: failure is still closed, never a fallback.
        p=self.cli();self.assertNotEqual(p.returncode,0)
        self.assertEqual(json.loads((Path(c['output'])/'STATUS.json').read_text())['status'],'STOP_REQUIRED')
        self.assertFalse((Path(c['output'])/'arms').exists())

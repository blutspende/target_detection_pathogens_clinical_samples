import copy
import csv
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from guard_v4 import ROOT, PB, new_output, atomic_json, sha, Bound, identity
from negctrl_v4 import gate, compare, control_ids
import fixture_v4


class PortTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp',prefix='v4 space ')
        self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)

    def cli(self, config, *args, cwd=None):
        return subprocess.run([sys.executable,'-B',str(ROOT/'scripts/tdpcs_v4.py'),'--config',str(config),*args],cwd=cwd or ROOT,capture_output=True,text=True,timeout=60)

    def fixture(self):
        self.c=fixture_v4.build(self.p);return self.p/'config.json'

    def test_exact_rational_boundary_integers_and_unequal_exposures(self):
        self.assertTrue(gate(3,13,0,7));self.assertFalse(gate(3,14,0,7))
        self.assertFalse(gate(2,12,0,7));self.assertFalse(gate(3,10000,0,2))
        for values in [(True,13,0,7),(3,13,0,0),(3.0,13,0,7),(14,13,0,7)]:
            with self.assertRaises(ValueError):gate(*values)

    def test_missing_control_is_not_evaluable_and_baseline_explicit(self):
        libs={'p':dict(bucket='c1',donor_id='d',flowcell_id='f')}
        r=compare('p','20','kraken',200,libs,{'p':100},{'p':{'20':{'count_1':5}}},dict(trusted=1,supported=True,predicted_prob=.9,threshold=.5))
        self.assertEqual(r['base_call'],1);self.assertEqual(r['status'],'not_evaluable')
        self.assertIsNone(r['control_gate']);self.assertIsNone(r['nc4_call']);self.assertIsNone(r['final_call'])

    def test_pool_excludes_both_shared_donors_and_smooths_once(self):
        libs={k:dict(bucket='c0',donor_id=k,flowcell_id='shared' if k in ('a','b') else k) for k in 'abcd'}
        self.assertEqual(control_ids('a',libs),['c','d'])
        feats={k:{'20':dict(count_1=3 if k=='a' else 0)} for k in libs}
        r=compare('a','20','kraken',200,libs,dict.fromkeys(libs,10),feats,dict(trusted=1,supported=True,predicted_prob=.9,threshold=.5))
        self.assertEqual(r['N_C'],20);self.assertEqual(r['control_rate'],.5/21)
        self.assertEqual(r['final_call'],1);self.assertEqual(r['nc4_call'],1)

    def test_output_protection_symlinks_traversal_and_existing(self):
        forbidden=[ROOT/'scripts/x',ROOT/'docs/port/x',ROOT/'.git/x',ROOT.parent/'revision/decisions/x',ROOT.parent/'publ_pipeline_s18_wt/x',ROOT/'runs/../x']
        for p in forbidden:
            with self.assertRaises(ValueError,msg=str(p)):new_output(p)
        target=self.p/'exists';target.mkdir()
        with self.assertRaises(ValueError):new_output(target)
        (self.p/'sym').symlink_to(self.p,target_is_directory=True)
        with self.assertRaises(ValueError):new_output(self.p/'sym/x')
        self.assertEqual(new_output(self.p/'new'),self.p/'new')

    def test_atomic_failure_retains_original(self):
        p=self.p/'result.json';atomic_json(p,{'good':1})
        with self.assertRaises(ValueError):atomic_json(p,{'bad':float('nan')})
        self.assertEqual(json.loads(p.read_text()),{'good':1})

    def test_config_plan_other_cwd_and_override_creates_nothing(self):
        config=self.fixture();out=self.p/'planned'
        r=self.cli(config,'--plan','--output',str(out),cwd='/')
        self.assertEqual(r.returncode,0,r.stderr);self.assertFalse(out.exists())
        self.assertTrue(json.loads(r.stdout)['no_tools_started'])

    def test_unknown_missing_config_and_threads_fail_without_output(self):
        self.fixture()
        for key,value in [('threads',5),('version','3.5'),('cutoff_bp',250),('unknown',1),('models',{})]:
            c=dict(self.c);c[key]=value;fixture_v4.js(self.p/'bad.json',c)
            r=self.cli(self.p/'bad.json');self.assertNotEqual(r.returncode,0);self.assertFalse((self.p/'output').exists())

    def test_input_hash_change_and_duplicate_manifest_fail(self):
        self.fixture();bound=Bound(self.c['input_manifest'])
        p=bound.path(self.c['taxonomy']);p.write_text(p.read_text()+'\n')
        with self.assertRaises(ValueError):bound.path(p)
        manifest=json.loads((self.p/'manifest.json').read_text());manifest['files'].append(manifest['files'][0]);fixture_v4.js(self.p/'manifest.json',manifest)
        with self.assertRaises(ValueError):Bound(self.c['input_manifest'])

    def test_reuse_e2e_three_arms_calls_controls_and_source_immutability(self):
        config=self.fixture();before={p:sha(p) for p in self.p.rglob('*') if p.is_file()}
        r=self.cli(config);self.assertEqual(r.returncode,0,r.stderr)
        out=self.p/'output';self.assertEqual(json.loads((out/'STATUS.json').read_text())['status'],'RESULTS_COMPLETE')
        for arm in self.c['arms']:
            with (out/'arms'/arm/'controls/NC4_MIN3/CALLS.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
            self.assertTrue(rows);self.assertTrue(all(x['final_call']==x['base_call'] for x in rows))
            self.assertTrue(all(x['status']=='evaluable' for x in rows))
            self.assertTrue(all(int(x['nc4_call'])<=int(x['base_call']) for x in rows))
        self.assertEqual(before,{p:sha(p) for p in before})
        self.assertFalse((out/'commands.jsonl').exists())

    def test_single_arms_no_other_tool_needed(self):
        self.fixture()
        for arm in ('kraken','blast'):
            c=copy.deepcopy(self.c);c['arms']=[arm];c['models']={arm:c['models'][arm]};c['output']=str(self.p/(arm+'_out'))
            fixture_v4.js(self.p/(arm+'.json'),c)
            r=self.cli(self.p/(arm+'.json'));self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual([p.name for p in (Path(c['output'])/'arms').iterdir()],[arm])

    def test_wrong_fold_or_missing_prediction_stops(self):
        self.fixture();p=self.p/'kraken_oof.csv'
        with p.open() as f:rows=list(csv.DictReader(f))
        rows[0]['fold']='leaked';fixture_v4.csvfile(p,rows);fixture_v4.refresh(self.p)
        r=self.cli(self.p/'config.json');self.assertNotEqual(r.returncode,0)
        self.assertIn('fold',r.stderr)
        self.assertEqual(json.loads((self.p/'output/STATUS.json').read_text())['status'],'STOP_REQUIRED')

    def test_numeric_feature_mutation_stops_migration(self):
        self.fixture();p=next(self.p.glob('SYNTHETIC*/reports/kraken/features.csv'))
        with p.open() as f:rows=list(csv.DictReader(f))
        if not rows:
            p=next(self.p.glob('*c1/reports/kraken/features.csv'))
            with p.open() as f:rows=list(csv.DictReader(f))
        rows[0]['union_count']=str(int(rows[0]['union_count'])+1);fixture_v4.csvfile(p,rows);fixture_v4.refresh(self.p)
        r=self.cli(self.p/'config.json');self.assertNotEqual(r.returncode,0)
        self.assertIn('migration',r.stderr)

    def test_subprocess_failure_and_grandchild_cleanup(self):
        from runtime_log import run_measured
        script=self.p/'fail.py';script.write_text('import sys\nprint("kept")\nsys.exit(7)\n')
        with self.assertRaises(subprocess.CalledProcessError):run_measured([sys.executable,'-B',script],self.p,'failed')
        self.assertEqual((self.p/'failed.stdout.txt').read_text().strip(),'kept')
        grand=self.p/'grand.pid';script=self.p/'grand.py'
        script.write_text('import subprocess,sys\np=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"])\nopen(sys.argv[1],"w").write(str(p.pid))\n')
        run_measured([sys.executable,'-B',script,grand],self.p,'grand')
        pid=int(grand.read_text());time.sleep(.03)
        stat=Path('/proc')/str(pid)/'stat'
        self.assertTrue(not stat.exists() or stat.read_text().split()[2]=='Z')

    def test_gapped_hsp_coverage_and_nohit_taxonomy_states(self):
        self.fixture();p=next(self.p.glob('*c1/evidence.csv'))
        from evidence import read_ledger
        rows=read_ledger(p);self.assertEqual(rows[0]['blast_aln_fraction'],1)
        self.assertEqual(rows[-1]['blast_search_status'],'no_hit')
        self.assertEqual(rows[5]['evidence_state'],'blast_only')

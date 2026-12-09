"""Independent checks of the new locked NC decision and reporting boundaries."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from p4_v41 import predict, validate_lock
from legacy_adapter import canonical
from negctrl_v4 import compare
from reuse_regression_v41 import equal_counts
from guard_v4 import ROOT
from fixture_v4 import build,js,refresh


class NewSemantics(unittest.TestCase):
    def test_adapter_does_not_corrupt_residuals_or_real_source_paths(self):
        self.assertEqual(canonical('residual'), 'residual')
        self.assertEqual(canonical('dual_UNFILTERED_ge200'),'tdpcs_UNFILTERED_ge200')
        self.assertEqual(canonical('/original/dual.csv'),'/original/dual.csv')

    def test_p4_rate_soft_hard_and_saved_glm_algebra(self):
        import math
        row=dict(x_s=3,N_s=100,x_C=0,N_C=100)
        f=dict(log1p_kraken_per_million=2,log1p_blast_per_million=3,concordant_fraction=.5)
        choice=dict(variant='RATE',threshold=math.log1p(30000))
        self.assertEqual(predict(choice,row,f,.8,True)['p4_call'],1)
        choice=dict(variant='SOFT025',threshold=math.log(4))
        self.assertAlmostEqual(predict(choice,row,f,.8,True)['p4_score'],math.log(4))
        choice=dict(variant='HARD_E4_M3',threshold=.5)
        self.assertEqual(predict(choice,row,f,.8,True)['p4_call'],1)
        choice=dict(variant='GLM_BASE_1',threshold=.5,final_fit=dict(standard_mean=[1,1,0],standard_sd=[2,2,1],coefficients=[-1,2,1,2]))
        self.assertAlmostEqual(predict(choice,row,f,.1,True)['p4_score'],1/(1+math.exp(-2)))
        self.assertEqual(predict(choice,row,None,.99,False)['p4_call'],0)

    def test_p4_rejects_outer_block_in_training(self):
        l=dict(status='LOCKED',primary_method='P4_NESTED_NC',length_cutoff_bp=200,parameters=[dict(outer_test='g',arm='tdpcs',inner_metrics=dict(inner_training_blocks=['g']))])
        with self.assertRaisesRegex(ValueError,'leakage'):validate_lock(l)

    def test_annotation_preserves_call_but_filter_requires_evaluable_control(self):
        libs={k:dict(bucket='c1' if k=='p' else 'c0',donor_id='d' if k in ('p','c') else 'e',flowcell_id='f' if k in ('p','c') else 'h') for k in ('p','c','other')}
        fs={k:{'t':dict(count_1=1)} for k in libs};den=dict.fromkeys(libs,100)
        pred=dict(trusted=1,supported=True,predicted_prob=.9,threshold=.5)
        self.assertEqual(compare('p','t','kraken',200,libs,den,fs,pred)['final_call'],1)
        self.assertEqual(compare('p','t','kraken',200,libs,den,fs,pred,mode='filter')['final_call'],0)
        del libs['c']
        row=compare('p','t','kraken',200,libs,den,fs,pred,mode='filter')
        self.assertIsNone(row['final_call']);self.assertEqual(row['status'],'not_evaluable')

    def test_duplicate_baseline_keys_are_not_collapsed(self):
        row=dict(method='tdpcs',library_id='s',TP=1,FP=0,FN=1,TN=3)
        with self.assertRaises(ValueError):equal_counts([row,row],[row])


class ControllerChoices(unittest.TestCase):
    def test_missing_p4_binding_cannot_activate_filter(self):
        import subprocess
        with tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp') as tmp:
            p=Path(tmp);c=build(p);c.update(control_rule='P4_NESTED_NC',control_mode='filter');js(p/'config.json',c)
            result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/tdpcs_v4.py'),'--config',str(p/'config.json')],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('P4 filter requires',result.stderr)
            self.assertFalse((p/'output/arms').exists())

    def test_p4_filter_and_default_annotation_same_frozen_scores(self):
        import subprocess
        with tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp') as tmp:
            p=Path(tmp);c=build(p)
            lock=dict(status='LOCKED',primary_method='P4_NESTED_NC',length_cutoff_bp=200,parameters=[dict(outer_test=f'f{i}',arm=a,variant='RATE',threshold=0,inner_metrics=dict(inner_training_blocks=[f'f{j}' for j in range(4) if j!=i])) for i in range(4) for a in c['arms']])
            js(p/'p4.json',lock)
            from guard_v4 import sha
            c.update(control_rule='P4_NESTED_NC',p4_lock=str(p/'p4.json'),p4_lock_sha256=sha(p/'p4.json'))
            for mode in ('annotate','filter'):
                c.update(control_mode=mode,output=str(p/mode));js(p/'config.json',c)
                result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/tdpcs_v4.py'),'--config',str(p/'config.json')],capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stderr)
            import csv
            def rows(mode):
                with (p/mode/'arms/tdpcs/controls/NC4_MIN3/CALLS.tsv').open() as f:return list(csv.DictReader(f,delimiter='\t'))
            a,b=rows('annotate'),rows('filter')
            self.assertEqual([r['p4_score'] for r in a],[r['p4_score'] for r in b])
            self.assertTrue(all(r['final_call']==r['base_call'] for r in a))
            self.assertTrue(all(r['final_call']==r['p4_call'] for r in b))

class IntervalRegression(unittest.TestCase):
    def test_interval_comparison_preserves_na_and_rejects_scientific_change(self):
        from reuse_regression_v41 import equal_intervals
        row=dict(method='a',population='c4',metric='FN',estimate=1.,lower=0.,upper=2.)
        self.assertEqual(equal_intervals([row],[dict(row)],('method','population','metric'))['rows'],1)
        with self.assertRaises(ValueError):
            equal_intervals([row],[dict(row,lower=None)],('method','population','metric'))
        with self.assertRaises(ValueError):
            equal_intervals([row],[dict(row,estimate=1.01)],('method','population','metric'))


class DeadlineCleanup(unittest.TestCase):
    def test_parent_deadline_terminates_running_child(self):
        import signal,os,time
        from guard_v4 import deadline_exceeded
        from runtime_log import run_measured
        with tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp') as tmp:
            out=Path(tmp);pidfile=out/'child.pid';script=out/'sleep.py'
            script.write_text('import os,sys,time\nopen(sys.argv[1],"w").write(str(os.getpid()))\ntime.sleep(30)\n')
            previous=signal.getsignal(signal.SIGALRM);timer=signal.getitimer(signal.ITIMER_REAL)
            started=time.monotonic()
            signal.signal(signal.SIGALRM,deadline_exceeded)
            signal.setitimer(signal.ITIMER_REAL,.3)
            try:
                with self.assertRaises(TimeoutError):run_measured([sys.executable,'-B',script,pidfile],out,'deadline')
            finally:
                signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)
                if timer[0]:signal.setitimer(signal.ITIMER_REAL,max(.1,timer[0]-(time.monotonic()-started)),timer[1])
            self.assertTrue(pidfile.is_file())
            child=Path('/proc')/pidfile.read_text()/'stat'
            self.assertTrue(not child.exists() or child.read_text().split()[2]=='Z')
            row=json.loads((out/'timing.jsonl').read_text())
            self.assertEqual(row['exit_code'],-9)

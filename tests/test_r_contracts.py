"""Bounded real R/GLMM tests on generated data, never biological libraries."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from guard_v4 import ROOT


class RContracts(unittest.TestCase):
    def run_r(self, name):
        with tempfile.TemporaryDirectory(dir=ROOT/'tests/.tmp') as tmp:
            env=dict(os.environ,TMPDIR=tmp,TEMP=tmp,TMP=tmp,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                     TDPCS_SIMULATION_REPORT=str(Path(tmp)/'simulation.json'))
            p=subprocess.run(['Rscript','--vanilla',str(ROOT/'tests'/name)],cwd=ROOT,env=env,capture_output=True,text=True,timeout=240)
            print(name+'\n'+p.stdout+p.stderr)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertIn('PASS:',p.stdout)

    def test_nested_models_and_failed_thresholds(self):
        self.run_r('test_model_validation.R')

    def test_independent_glmm_algebra_and_actual_inner_fit_audit(self):
        self.run_r('test_segment05_glmm.R')

    def test_actual_nested_glmm_all_three_arms(self):
        self.run_r('test_nested_glmm_arms.R')

    def test_literal_dynamic_cutoff_and_sparse_oracles(self):
        self.run_r('test_dynamic_oracle.R')

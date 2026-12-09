"""Independent checks of A1 weighting, pairing, missing rates and decision rules."""
from fractions import Fraction
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from concordance_ablation_v41 import bootstrap_draws,weighted_counts,interval,ratio,verdict,DRAW_HASH

class ConcordanceAblationTests(unittest.TestCase):
    def test_exact_frozen_draw_stream(self):
        groups=['FAZ82149','FBB14579','FBB14811','FBB15071','FBB16496','FBB17488']
        draws,mult,digest=bootstrap_draws(groups)
        self.assertEqual(digest,DRAW_HASH)
        self.assertEqual(len(draws),10001)
        np.testing.assert_array_equal(mult[0],np.ones(6))

    def test_donors_in_shared_block_do_not_become_one_donor(self):
        libs=[dict(flowcell_id='a',donor_id='d1',bucket='c4'),
              dict(flowcell_id='a',donor_id='d1',bucket='c5'),
              dict(flowcell_id='a',donor_id='d2',bucket='c4'),
              dict(flowcell_id='b',donor_id='d3',bucket='c4')]
        x=np.array([[2],[8],[10],[21]])
        mult=np.array([[1,1],[2,0],[0,2],[1,2]])
        actual=weighted_counts(libs,x,['c4','c5'],['a','b'],mult)[:,0]
        d1=(Fraction(2)+8)/2
        expected=[(d1+10+21)/3,(d1+10)/2,Fraction(21),(d1+10+2*21)/4]
        np.testing.assert_allclose(actual,list(map(float,expected)),rtol=0,atol=1e-14)

    def test_paired_difference_does_not_subtract_ci_limits(self):
        left=np.array([2,0,1,2,3,4],float)
        right=left+7
        d=interval(left-right)
        self.assertEqual((d['estimate'],d['lower'],d['upper']),(-7,-7,-7))

    def test_undefined_recall_stays_undefined(self):
        d=interval(ratio([0,0,1],[0,0,2]))
        self.assertIsNone(d['estimate'])
        self.assertEqual(d['undefined_resamples'],1)
        self.assertIsNone(d['lower'])

    def test_locked_decision_handles_tradeoff_uncertainty_and_equality(self):
        self.assertEqual(verdict([dict(lower=0,upper=2),dict(lower=1,upper=2)],False),'ja')
        self.assertEqual(verdict([dict(lower=-2,upper=0),dict(lower=-2,upper=-1)],False),'nein')
        self.assertEqual(verdict([dict(lower=-1,upper=1)],False),'unklar')
        self.assertEqual(verdict([dict(lower=1,upper=2),dict(lower=-2,upper=-1)],False),'unklar')
        self.assertEqual(verdict([dict(lower=0,upper=0)],True),'nein')

if __name__=='__main__': unittest.main()

"""Synthetic-only tests of the actual adapter, including every P2 FIX fixture."""
import ast
import collections
import copy
import itertools
import json
import math
import random
import unittest
from fractions import Fraction as F
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from legacy_adapter import report_v4 as a
a.ROOT=Path(__file__).resolve().parents[1]
a.P2=a.ROOT/'tests/fixtures'
import numpy as np


def frozen_functions():
    """Compile only the frozen pure CI functions, never a project module/driver."""
    ns=dict(collections=collections,math=math,random=random)
    for path,names in [(a.ROOT/'tests/fixtures/ci_oracles.py',{'metrics','paired_cluster_ci'}),
                       (a.ROOT/'tests/fixtures/ci_oracles.py',{'interval'})]:
        tree=ast.parse(path.read_text())
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        assert {n.name for n in nodes}==names
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),ns)
    return ns


def fake_inputs():
    libs=[];den={};features={};oofs={};common={200:{}};grids={};universe={};thresholds=[]
    for g in range(6):
        for bucket in range(6):
            lib=f'd{g}_c{bucket}'
            libs.append(dict(library_id=lib,donor_id=f'd{g}',flowcell_id=f'f{g}',bucket=f'c{bucket}'))
            den[lib]=100
            universe[lib]={'1','2','3'}
        for view in ('common','native'):
            thresholds.append(dict(method='epi2me_'+view,outer_test=f'f{g}',threshold=.005 if view=='common' else None))
    for arm in a.ARMS:
        features[200,arm]={};oofs[200,arm]={}
        for r in libs:
            lib=r['library_id'];control=r['bucket']=='c0'
            for tax in ('1','2'):
                count=0 if control else 5
                if count:
                    features[200,arm][lib,tax]=dict(count_1=str(count),count_2=str(count),union_count=str(count))
                    oofs[200,arm][lib,tax]=dict(trusted='1',predicted_prob='.9',supported='TRUE')
                common[200][lib,tax,arm+'_glmm']=dict(call='0' if control else '1')
    for r in libs:
        lib=r['library_id']
        for tax in ('1','2'):
            for view in ('common','native'):
                for f in a.GRID:grids[lib,tax,view,f]=int(r['bucket']!='c0')
            for ref in a.REFS:
                common[200][lib,tax,ref]=dict(call=str(int(r['bucket']!='c0' and not ref.endswith('native_train85'))))
    lock={'populations':{'expected_taxids':['1']}}
    return (libs,den,features,oofs,common,grids,universe,universe,thresholds),lock


class AdapterTests(unittest.TestCase):
    def test_primary_and_S15_universe_serializations(self):
        expected={'p':{'1','2'},'c':{'1'}}
        self.assertEqual(a.normalize_universe({'p':['1','2'],'c':['1']}),expected)
        self.assertEqual(a.normalize_universe([dict(library_id='p',taxid='1'),dict(library_id='p',taxid='2'),dict(library_id='c',taxid='1')]),expected)
        with self.assertRaises(ValueError):a.normalize_universe([dict(library_id='p',taxid='1')]*2)

    def test_all_P2_FIX_fixtures_exercise_adapter(self):
        path=a.P2/'p2_oracles.py'
        tree=ast.parse(path.read_text())
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='synthetic_checks')
        ns=dict(F=F,AXES=a.AXES,named=a.named,full=a.full,row=a.row,grid_coverage=a.grid_coverage,
                NA=a.NA,COUNTEREXAMPLE=a.COUNTEREXAMPLE,NO_COUNTEREXAMPLE=a.NO_COUNTEREXAMPLE)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),ns)
        checked=ns['synthetic_checks']()
        self.assertEqual(len(checked),43)
        self.assertTrue(all(checked.values()))

    def test_all_required_grid_keys(self):
        keys=[]
        for scope,cuts in [('primary_frozen_ge200',[200]),('secondary_common_five_cutoff',a.CUTS)]:
            for rule,arm,cut,view,f,pop,axis in itertools.product(a.RULES,a.ARMS,cuts,['common','native'],a.GRID,a.STRATA,a.AXES):
                keys.append((scope,rule,arm,cut,view,f,pop,axis))
        self.assertEqual(len(keys),15120);self.assertEqual(len(set(keys)),15120)
        self.assertEqual(sum(k[0]=='primary_frozen_ge200' for k in keys),2520)
        self.assertEqual(sum(k[:4]==('primary_frozen_ge200','NC4_MIN3','dual',200) for k in keys),168)

    def test_exact_gate_boundary_and_no_epsilon(self):
        self.assertTrue(a.gate(3,13,0,7))
        self.assertFalse(a.gate(3,14,0,7))
        self.assertTrue(a.gate(3,12,0,7))
        self.assertFalse(a.gate(2,12,0,7))
        self.assertTrue(a.gate(1,1,0,100,min_count=1))
        for ns,nc in itertools.product([1,3,7,50,100],[1,4,50,100]):
            for x,xc in itertools.product(range(min(ns,5)+1),range(min(nc,5)+1)):
                for R in [2,4,8]:
                    expected=x>=3 and F(2*x+1,2*(ns+1))/F(2*xc+1,2*(nc+1))>=R
                    self.assertEqual(a.gate(x,ns,xc,nc,R),expected)

    def test_invalid_missing_control_and_counts_stop(self):
        for args in [(3,0,0,10),(11,10,0,10),(3,10,-1,10),(3,10,0,0),(3.,10,0,10)]:
            with self.assertRaises(ValueError):a.gate(*args)
        libs={'p':dict(bucket='c4',donor_id='d',flowcell_id='f')}
        with self.assertRaises(ValueError):a.control_ids('p',libs,'NC4_MIN3')

    def test_pool_excludes_every_coflowcell_and_smooths_once(self):
        libs={k:dict(bucket=b,donor_id=d,flowcell_id=f) for k,b,d,f in [
            ('p','c4','d1','f1'),('c1','c0','d1','f1'),('c2','c0','d2','f1'),('c3','c0','d3','f2'),('c4','c0','d4','f3')]}
        self.assertEqual(a.control_ids('p',libs,'NC4_MIN3'),['c1'])
        self.assertEqual(a.control_ids('p',libs,'S_POOL'),['c3','c4'])
        self.assertEqual(a.control_ids('c1',libs,'NC4_MIN3'),['c3','c4'])
        pooled=F(1,2*(100+100+1))
        separately=(F(1,2*101)+F(1,2*101))/2
        self.assertNotEqual(pooled,separately)
        self.assertTrue(a.gate(3,100,0,200))

    def test_paired_draws_intervals_and_donor_weighting_match_frozen(self):
        # 8 donors in six blocks, unequal library counts; original estimator oracle.
        rows=[];libs=[];pl=[]
        for d in range(8):
            for j in range(1+d%3):
                lib=f'd{d}_{j}';flow=f'f{d%6}'
                libs.append(dict(library_id=lib,donor_id=f'd{d}',flowcell_id=flow,bucket='c4'))
                ycall=[(1,int(d%2==0)),(1,int(j==0)),(0,int(d%3==0)),(0,0)]
                cs=[sum(y*c for y,c in ycall),sum((1-y)*c for y,c in ycall),sum(y*(1-c) for y,c in ycall),sum((1-y)*(1-c) for y,c in ycall),0]
                pl.append(cs)
                for tax,(y,c) in enumerate(ycall):rows.append(dict(library_id=lib,donor_id=f'd{d}',flowcell_id=flow,method='m',truth=y,call=c))
        frozen=frozen_functions()
        original=frozen['paired_cluster_ci'](rows,['m'],replicates=123,seed=20261129)
        ci=a.CI(libs,reps=123);s=a.metrics(ci.counts(np.array(pl),['c4']),'c4')
        for metric in ('recall','ppv'):
            expected=original['methods']['m'][metric];actual=ci.interval(s[metric])
            for key in ('estimate','lower','upper'):self.assertAlmostEqual(expected[key],actual[key],places=13)
        draws=[]
        frozen['metrics']=lambda rs: draws.append([r['flowcell_id'] for r in rs]) or {}
        frozen['paired_cluster_ci']([dict(flowcell_id=g,method='m') for g in ci.groups],['m'],replicates=123,seed=20261129)
        self.assertEqual(draws,ci.draws)

    def test_paired_CI_and_null_point_bounds(self):
        libs=[dict(library_id=str(i),donor_id=str(i),flowcell_id=str(i),bucket='c4') for i in range(6)]
        ci=a.CI(libs,reps=4)
        left=np.array([0,0,0,1,1]);right=np.array([0,0,1,0,1])
        got=ci.interval(left-right);self.assertEqual((got['lower'],got['upper']),(-1,0))
        null=ci.interval(np.array([np.nan,0,1,2,np.nan]))
        self.assertIsNone(null['lower']);self.assertIsNone(null['upper'])
        self.assertEqual(null['defined_resamples'],3);self.assertEqual(null['undefined_resamples'],1)

    def test_no_calls_c0_MCC_and_retained_FN(self):
        counts=np.array([[0,0,11,7,0.]])
        m=a.metrics(counts,'c4')
        self.assertEqual(m['recall'][0],0);self.assertTrue(np.isnan(m['ppv'][0]));self.assertTrue(np.isnan(m['MCC'][0]))
        m=a.metrics(np.array([[0,0,0,18,0.]]),'c0')
        for key in ('recall','Fbeta_0p5','F1','Fbeta_2','MCC'):self.assertTrue(np.isnan(m[key][0]))

    def test_complete_real_adapter_on_synthetic_inputs(self):
        inputs,lock=fake_inputs()
        keys,truth,methods,audit=a.arrays_for_universe(inputs[6],[200],inputs,lock)
        self.assertEqual(len(methods),36)
        self.assertEqual(len(audit),len(keys)*15)
        self.assertEqual(sum(truth),30)
        for arm in a.ARMS:
            new=methods[a.method_id('NC4_MIN3',arm,200)]['calls'];old=methods[a.method_id('UNFILTERED',arm,200)]['calls']
            self.assertTrue(np.all(new<=old));self.assertEqual(int(sum(new)),60)
        missing=[r for r in audit if r['taxid']=='3']
        self.assertTrue(all(r['call']==0 and r['score_placeholder'] and not r['supported'] for r in missing))
        perlib=a.per_library(keys,methods['dual_NC4_MIN3_ge200']['calls'],truth,methods['dual_NC4_MIN3_ge200']['scores'],inputs[0])
        self.assertEqual(int(perlib[:,0].sum()),30);self.assertEqual(int(perlib[:,1].sum()),30)
        self.assertEqual(int(perlib[:,2].sum()),0)

    def test_existing_feature_missing_OOF_stops(self):
        inputs,lock=fake_inputs()
        del inputs[3][200,'kraken']['d0_c1','1']
        with self.assertRaises(ValueError):a.arrays_for_universe(inputs[6],[200],inputs,lock)

    def test_anchor_safety_and_grid_overrides(self):
        p={s:dict(recall=F(1,2),B0=F(1,10),Boff=F(1,10),Boff45=F(1,10),Bcohort=F(1,10),cohort_PPV=F(9,10)) for s in a.STRATA}
        e=copy.deepcopy(p)
        for s in a.STRATA:e[s]['B0']=F(2,10)
        self.assertEqual(a.anchor_decision(p,e),'ja')
        e['c5']['recall']=F(6,10)
        self.assertEqual(a.anchor_decision(p,e),'nein')
        self.assertEqual(a.aggregate_overall(dict(common='ja',native='ja'),dict(common='counterexample',native=a.NA))[0],'nein')
        self.assertEqual(a.aggregate_overall(dict(common='ja',native='ja'),dict(common=a.NA,native=a.NA))[0],a.NA)


if __name__=='__main__':
    unittest.main(verbosity=2)

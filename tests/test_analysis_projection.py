import ast,csv,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).absolute().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import test_evidence
from evidence import build_ledger
from sample_taxon_features import build_features
from analysis_projection import project,Scope,contract,method_contract,abundance_calls
from epi2me_fair import native_report_calls,import_bracken
class ProjectionTests(unittest.TestCase):
 def setUp(self):
  self.f=test_evidence.EvidenceTests(methodName='test_exact_states_and_rescue');self.f.setUp();self.addCleanup(self.f.doCleanups)
  self.policy={'id':'SYNTHETIC_SCOPE','exclude_taxids':['1502'],'exclude_ancestor_taxids':['848'],'require_ancestor':'2'}
  self.scope=Scope(self.policy,{'20':'2','30':'2','2':'1','1':'1','5476':'1','4932':'1','851':'848','76859':'848','848':'2','1502':'2'})
  self.meta=dict(library_id='SYNTHETIC',checkpoint='fixture',group_id='g',file_id='s',is_control=False)
 def test_projection_equals_independent_single_arm_ledger_builders(self):
  tdpcs=self.f.ledger()
  # Independent builders run on separately disabled raw classifier files, not projected tables.
  for arm in ('kraken','blast'):
   p=self.f.p;empty=p/'empty';empty.write_text('');ids=p/'all_ids'
   ids.write_text('read_id,blast_queried,selection_reason\n'+''.join(f'r{i},{int(arm=="blast")},fixture\n' for i in range(1,7)))
   independent=build_ledger(self.f.fa,self.f.k if arm=='kraken' else empty,self.f.rep if arm=='kraken' else empty,self.f.b if arm=='blast' else empty,ids,arm,self.f.tax)
   actual=build_features(project(tdpcs,arm,self.scope),self.meta,arm,12,'SYNTHETIC')
   oracle=build_features(independent,self.meta,arm,12,'SYNTHETIC')
   self.assertEqual(actual,oracle)
 def test_scope_keeps_rows_denominator_and_excludes_all_fusobacterium_and_fungi(self):
  tdpcs=self.f.ledger();tdpcs[0].update(kraken_species_taxid='5476',blast_species_taxid='851');tdpcs[0]['evidence_state']='both_disagree'
  tdpcs[1].update(kraken_species_taxid='4932',blast_species_taxid='76859');tdpcs[1]['evidence_state']='both_disagree'
  tdpcs[2].update(kraken_species_taxid='1502');tdpcs[2]['evidence_state']='kraken_only'
  result=project(tdpcs,'tdpcs',self.scope)
  self.assertEqual([r['evidence_state'] for r in result[:3]],['neither']*3)
  self.assertEqual(len(result),6);self.assertEqual(tdpcs[0]['kraken_species_taxid'],'5476')
  features=build_features(result,self.meta,'tdpcs',12,'SYNTHETIC')
  self.assertTrue(all(r['denominator']==12 and r['eligible_reads']==6 for r in features))
  self.assertFalse({r['taxid'] for r in features}&{'5476','4932','851','76859','1502'})
 def test_contract_ids_separate_arms_methods_scope_and_search(self):
  ids={contract('SEARCH',self.policy,'TAX',a)['id'] for a in ('kraken','blast','tdpcs')};self.assertEqual(len(ids),3)
  c=contract('SEARCH',self.policy,'TAX','tdpcs')['id']
  self.assertNotEqual(c,contract('OTHER',self.policy,'TAX','tdpcs')['id'])
  self.assertNotEqual(c,contract('SEARCH',dict(self.policy,id='OTHER_SCOPE'),'TAX','tdpcs')['id'])
  self.assertEqual(len({method_contract(c,m)['id'] for m in ('evidence','glmm','abundance')}),3)
 def test_threshold_grid_no_zero_support_call_and_common_denominator(self):
  f=build_features(self.f.ledger(),self.meta,'tdpcs',1000,'SYNTHETIC')
  calls=abundance_calls(f,[0,.002,.005])
  self.assertEqual([r['call'] for r in calls],[1,1,0,1,1,0])
  with self.assertRaises(ValueError):abundance_calls(f,[-1])
 def test_native_strict_rounding_and_full_offscope_denominator(self):
  self.assertEqual(native_report_calls({'a':5,'outside':995},.005)['a'],0)
  self.assertEqual(native_report_calls({'a':6,'outside':994},.005)['a'],1)
  self.assertEqual(native_report_calls({'a':1,'U':999},.0005)['a'],1)
 def test_bracken_storage_preserves_unrounded_estimates_and_native_fraction(self):
  p=self.f.p/'raw.bracken';p.write_text('name\ttaxonomy_id\ttaxonomy_lvl\tkraken_assigned_reads\tadded_reads\tnew_est_reads\tfraction_total_reads\nSpecies alpha\t20\tS\t2\t0.5\t2.5\t0.25\nSpecies beta\t30\tS\t7\t0.5\t7.5\t0.75\n')
  rows=import_bracken(p,20)
  self.assertEqual(rows[0]['new_est_reads'],'2.5');self.assertEqual(rows[0]['fraction_total_reads'],'0.25');self.assertEqual(rows[0]['common_abundance_fraction'],.125)
  with self.assertRaises(ValueError):import_bracken(p,1)
if __name__=='__main__':unittest.main()

class AbundanceSelectionTests(unittest.TestCase):
 def test_no_heldout_labels_and_ppv_target_unattained(self):
  from analysis_projection import select_abundance
  rows=[dict(group_id='g1',union_count=10,denominator=1000,contained=1),dict(group_id='g2',union_count=1,denominator=1000,contained=0),dict(group_id='g1',union_count=0,denominator=1000,contained=1)]
  v=select_abundance(rows,['g1','g2'],['g3'],grid=[0,.005,.02]);self.assertEqual(v['threshold'],.005);self.assertEqual(v['curve'][1]['recall'],.5)
  with self.assertRaisesRegex(ValueError,'leakage'):select_abundance(rows,['g1'],['g2'])
  changed=[dict(r,contained=0) for r in rows]
  self.assertEqual(select_abundance(changed,['g1','g2'],['g3'])['status'],'target_not_attained')

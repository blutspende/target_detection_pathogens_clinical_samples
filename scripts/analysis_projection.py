"""Revision-v4.1 pure arm projection, extracted without historical drivers."""
import copy, math
from evidence import validate_ledger, FLOAT_FIELDS
GRID = [0, .00001, .00005, .0001, .0005, .001, .005]


class Scope:
 def __init__(self,policy,parents,merged=None):
  self.policy=policy;self.parents=parents;self.merged=merged or {}
  self.groups=policy.get('taxon_groups',{})
  members=[t for g in self.groups.values() for t in g['members']]
  if len(members)!=len(set(members)):raise ValueError('Overlapping prespecified taxon groups')
 def group(self,tid):
  """Only declared members/descendants, not a whole-genus/name-based alias."""
  seen=set();cur=tid
  while cur:
   if cur in seen:raise ValueError('Taxonomy cycle in group')
   seen.add(cur)
   if cur in self.merged:cur=self.merged[cur];continue
   for gid,g in self.groups.items():
    if cur in g['members']:return gid,g['name']
   if cur not in self.parents:return None
   nxt=self.parents[cur]
   if nxt==cur:break
   cur=nxt
  return None
 def tied_group(self,row):
  if row.get('blast_resolution')!='ambiguous_or_unresolved':return None
  raw=(row.get('blast_raw_taxids') or '').split(';')
  groups=[self.group(t) for t in raw]
  return groups[0] if groups and groups[0] and all(g==groups[0] for g in groups) else None
 def reason(self,tid):
  if not tid:return ''
  if tid in self.policy['exclude_taxids']:return 'prespecified_rare_member'
  seen=set();cur=tid;anc=set()
  while cur:
   if cur in seen:raise ValueError('Taxonomy cycle in scope')
   seen.add(cur);anc.add(cur)
   if cur not in self.parents:raise ValueError('Missing canonical taxonomy in scope: '+cur)
   nxt=self.parents[cur]
   if nxt==cur:break
   cur=nxt
  if self.policy['require_ancestor'] not in anc:return 'outside_bacterial_scope'
  if anc & set(self.policy['exclude_ancestor_taxids']):return 'prespecified_Fusobacterium_uncertainty'
  return ''

def project(rows,arm,scope):
 if arm not in ('kraken','blast','tdpcs'):raise ValueError('Unknown arm')
 out=copy.deepcopy(rows)
 for r in out:
  for classifier in ('kraken','blast'):
   tid=r[classifier+'_species_taxid'];reason=scope.reason(tid)
   if (classifier=='kraken' and arm=='blast') or (classifier=='blast' and arm=='kraken'):reason='disabled_comparison_arm'
   r[classifier+'_source_species_taxid']=tid
   r[classifier+'_source_species_name']=r[classifier+'_species_name']
   r[classifier+'_analysis_group']=''
   r[classifier+'_analysis_exclusion']=reason
   if reason:r[classifier+'_species_taxid']=r[classifier+'_species_name']=None
   else:
    grouped=scope.group(tid) if tid else (scope.tied_group(r) if classifier=='blast' else None)
    if grouped:
     r[classifier+'_species_taxid'],r[classifier+'_species_name']=grouped
     r[classifier+'_analysis_group']=grouped[0]
  if arm=='kraken':
   r.update(blast_queried=0,blast_hit_count=0,blast_search_status='disabled',blast_resolution='disabled',blast_taxonomy_status='disabled',blast_raw_taxids=None,blast_unresolved_taxids='')
   for f in FLOAT_FIELDS:r[f]=None
  if arm=='blast':r.update(kraken_status='disabled',kraken_assigned_taxid=None,kraken_resolution='disabled',kraken_taxonomy_status='disabled')
  k,b=r['kraken_species_taxid'],r['blast_species_taxid']
  r['evidence_state']=('both_agree' if k==b else 'both_disagree') if k and b else ('kraken_only' if k else ('blast_only' if b else 'neither'))
  r['analysis_scope']=scope.policy['id']
 validate_ledger(out);return out

def abundance_calls(features,grid=GRID):
 if any(not isinstance(t,(int,float)) or not math.isfinite(t) or t<0 or t>1 for t in grid):raise ValueError('Invalid fraction grid')
 return [dict(taxid=r['taxid'],count=r['union_count'],denominator=r['denominator'],abundance_fraction=r['abundance_fraction'],cutoff_fraction=t,
    call=int(r['union_count']>0 and r['abundance_fraction']>=t)) for r in features for t in grid]

def select_abundance(rows,training_groups,heldout_groups,target=.85,grid=GRID):
 """Model-free operating point; caller supplies outer-training rows including unsupported truth rows.
 No normalization/taxonomic tuning is learned here. Held-out labels cannot enter.
 """
 if set(training_groups)&set(heldout_groups) or not rows or any(r['group_id'] not in training_groups for r in rows):raise ValueError('Abundance selection leakage/group mismatch')
 if any(r['contained'] not in (0,1) or r['denominator']<=0 or r['union_count']<0 for r in rows):raise ValueError('Invalid complete benchmark rows')
 total_positive=sum(r['contained'] for r in rows);curve=[]
 for t in grid:
  calls=[r['union_count']>0 and r['union_count']/r['denominator']>=t for r in rows]
  tp=sum(c and r['contained']==1 for c,r in zip(calls,rows));fp=sum(c and r['contained']==0 for c,r in zip(calls,rows))
  curve.append(dict(threshold=t,tp=tp,fp=fp,recall=tp/total_positive if total_positive else 0,ppv=tp/(tp+fp) if tp+fp else None))
 feasible=[r for r in curve if r['ppv'] is not None and r['ppv']>=target]
 best=min(feasible,key=lambda r:(-r['recall'],r['threshold'])) if feasible else None
 return dict(threshold=best['threshold'] if best else None,status='selected' if best else 'target_not_attained',target=target,curve=curve,training_groups=sorted(training_groups),heldout_groups=sorted(heldout_groups))

from contracts_v4 import feature_contract
from guard_v4 import identity

def contract(source, policy, taxonomy_sha, arm):
 return feature_contract(source, policy, taxonomy_sha, arm, 200)

def method_contract(feature_id, method, **settings):
 payload=dict(schema='tdpcs-port-decision-1',feature_contract=feature_id,method=method,settings=settings)
 return dict(id=identity(payload),payload=payload)

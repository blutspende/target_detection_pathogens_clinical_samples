"""Read-only comparator semantics, separated from workflow execution."""
import csv, math
from pathlib import Path
from fractions import Fraction

def grouped_calls(counts, fraction, scope, view, common_denominator=None):
 """Full native table including U -> member filter -> scoped group OR.

 `counts` retains original taxids/count strings. Common fractions are independent
 of native totals, and positive support is required even at fraction zero.
 """
 if view not in ('common','native'):raise ValueError('explicit comparator view required')
 f=Fraction(str(fraction))
 if not 0<=f<1:raise ValueError('invalid comparator fraction')
 numbers={t:Fraction(str(n)) for t,n in counts.items()}
 if any(n<0 for n in numbers.values()):raise ValueError('negative comparator count')
 total=sum(numbers.values())
 if view=='native' and any(n.denominator!=1 for n in numbers.values()):raise ValueError('native table requires integer original counts')
 den=total if view=='native' else common_denominator
 if den is None or den<=0:raise ValueError('missing comparator exposure')
 cutoff=round(f*den) if view=='native' else f*den
 result={};members=[]
 for tid,n in numbers.items():
  call=int(n>cutoff) if view=='native' else int(n>0 and n>=cutoff)
  # U contributes to the total; it never becomes a biological group candidate.
  if tid=='0':continue
  reason=scope.reason(tid)
  group=scope.group(tid)
  analysis=group[0] if group else tid
  members.append(dict(taxid=tid,analysis_taxid=analysis,count=str(n),call=call,excluded=reason))
  if not reason:result[analysis]=max(result.get(analysis,0),call)
 return dict(view=view,denominator=str(den),native_full_total=str(total),calls=result,members=members)
def native_report_calls(counts,threshold):
 """v2.13.0 report semantics for one sample, ALL taxa before scope exclusion.
 Native report aggregates samples globally; this study invokes each library separately.
 """
 if not 0<=threshold<1 or any(n<0 for n in counts.values()):raise ValueError('Fraction and nonnegative counts required')
 cutoff=round(threshold*sum(counts.values()))
 return {t:int(n>cutoff) for t,n in counts.items()}

def import_bracken(path,denominator,required_taxids=()):
 """Raw estimator/common fractions only, NEVER infer native report calls.

 The native species table also includes Unclassified and lineage transformations;
 its total cannot be recovered from the Bracken species rows alone.
 """
 with Path(path).open() as f:
  reader=csv.DictReader(f,delimiter='\t');needed={'name','taxonomy_id','taxonomy_lvl','kraken_assigned_reads','added_reads','new_est_reads','fraction_total_reads'}
  if not needed<=set(reader.fieldnames or []):raise ValueError('Raw Bracken columns missing')
  raw=list(reader)
 import math
 seen=set();rows=[]
 for r in raw:
  t=r['taxonomy_id']
  if t in seen or not t.isdigit() or r['taxonomy_lvl']!='S':raise ValueError('Duplicate/non-species Bracken row')
  seen.add(t);n=float(r['new_est_reads']);frac=float(r['fraction_total_reads'])
  if denominator<=0 or not math.isfinite(n) or n<0 or not math.isfinite(frac) or not 0<=frac<=1:raise ValueError('Invalid Bracken values/denominator')
  if n>denominator:raise ValueError('Bracken count exceeds eligible/common population')
  rows.append(dict(r,common_denominator=denominator,common_abundance_fraction=n/denominator,
                   raw_count_kind='Bracken_estimated; not unique read assignments',
                   native_calls_status='UNAVAILABLE_FROM_BRACKEN_ALONE; import full native abundance table'))
 return rows

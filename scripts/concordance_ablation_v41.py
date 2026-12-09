#!/usr/bin/env python3
"""PORT-A1 paired evaluation of saved nested-CV refits; no classification/fits.

Writes only revision/port/A1. The method is defined in A1_METHOD_LOCK.json.
Historical identifiers are read through docs/LEGACY_MAPPING.md's adapter.
"""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import collections
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import resource
import signal
import time
import numpy as np
from legacy_adapter import canonical

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'revision/port/A1'
WITHOUT = 'TDPCS_without_concordance'
WITH = 'TDPCS_v41_with_concordance'
COMMON = 'EPI2ME_common_train85'
NATIVE = 'EPI2ME_native_fixed0p5'
METHODS = [WITHOUT, WITH, COMMON, NATIVE]
CONTRASTS = [(WITHOUT,WITH),(WITHOUT,COMMON),(WITHOUT,NATIVE),(WITH,COMMON),(WITH,NATIVE)]
POPS = dict(c4=['c4'],c5=['c5'],c4_c5=['c4','c5'],cohort=['c0','c1','c2','c3','c4','c5'],
            c0=['c0'],c1=['c1'],c2=['c2'],c3=['c3'],spiked_c1_c5=['c1','c2','c3','c4','c5'])
BG = dict(B0=('c0','calls'),Boff=('spiked_c1_c5','offpanel_per_library'),
          Boff45=('c4_c5','offpanel_per_library'),Bcohort=('cohort','FP'))
DRAW_HASH = 'c6f82834707f9518299d56e7d128fec50ccdd00f62f85b314a5e02cc73c2beb9'

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def output(rel):
    p = (OUT/rel).resolve()
    require(p.is_relative_to(OUT.resolve()),'output outside A1')
    p.parent.mkdir(parents=True,exist_ok=True)
    return p

def save(rel, data):
    output(rel).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')

def read(path):
    path = Path(path)
    with path.open(newline='') as f:
        return list(csv.DictReader(f,delimiter='\t' if path.suffix=='.tsv' else ','))

def tsv(rel, rows):
    require(bool(rows),'empty '+rel)
    with output(rel).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
        w.writeheader(); w.writerows(rows)

def ratio(a,b):
    a,b=np.broadcast_arrays(np.asarray(a,float),np.asarray(b,float))
    return np.divide(a,b,out=np.full(a.shape,np.nan),where=b!=0)

def interval(a):
    a=np.asarray(a,float)
    v=np.sort(a[1:][np.isfinite(a[1:])]); n=len(v); ok=bool(np.isfinite(a[0]))
    return dict(estimate=float(a[0]) if ok else None,
        lower=float(v[math.floor(.025*(n-1))]) if ok and n else None,
        upper=float(v[math.floor(.975*(n-1))]) if ok and n else None,
        total_resamples=len(a)-1,defined_resamples=n,undefined_resamples=len(a)-1-n,
        undefined_reason='' if ok and n==len(a)-1 else 'zero_positive_or_call_denominator')

def bootstrap_draws(groups):
    groups=sorted(groups); rng=random.Random(20261129)
    draws=[groups]+[rng.choices(groups,k=len(groups)) for _ in range(10000)]
    digest=hashlib.sha256(json.dumps(draws,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    mult=np.array([[d.count(g) for g in groups] for d in draws],float)
    return draws,mult,digest

def weighted_counts(libs,counts,buckets,groups,mult):
    """Equal donor means of equal within-donor/population library counts."""
    sums=[]; nd=[]
    for g in groups:
        ds=collections.defaultdict(list)
        for i,lib in enumerate(libs):
            if lib['flowcell_id']==g and lib['bucket'] in buckets:
                ds[lib['donor_id']].append(i)
        sums.append(sum((np.mean(counts[ix],axis=0) for ix in ds.values()),np.zeros(counts.shape[1])))
        nd.append(len(ds))
    return ratio(mult@np.array(sums),(mult@np.array(nd))[:,None])

def verdict(primary, identical_calls):
    if identical_calls:
        return 'nein'
    if all(r['lower'] is not None and r['lower']>=0 for r in primary) and any(r['lower']>0 for r in primary):
        return 'ja'
    if all(r['upper'] is not None and r['upper']<=0 for r in primary) and any(r['upper']<0 for r in primary):
        return 'nein'
    return 'unklar'

def check_inputs():
    lock=json.loads((OUT/'A1_METHOD_LOCK.json').read_text())
    require(lock['status']=='LOCKED','method not locked')
    expected=lock.pop('SHA'); lock.pop('SHA_definition')
    actual=hashlib.sha256(json.dumps(lock,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    require(actual==expected,'method lock payload changed')
    for r in lock['files']:
        require(sha(ROOT/r['path'])==r['sha256'],'locked file changed: '+r['path'])
    manifest=json.loads((OUT/'results/INPUT_MANIFEST_BEFORE.json').read_text())
    for r in manifest['source_files']:
        require(sha(ROOT/r['path'])==r['sha256'],'source changed: '+r['path'])
    gate=json.loads((OUT/'results/precheck/GATE.json').read_text())
    require(gate['status']=='PASS','refit gate failed')
    for mode in ('precheck','ablation'):
        complete=json.loads((OUT/f'results/{mode}/COMPLETE.json').read_text())
        require(complete['fits']==36 and complete['seed']==20261128,'wrong nested refit')
        if mode=='ablation':
            require(datetime.fromisoformat(complete['started_at'].replace('Z','+00:00'))>datetime.fromisoformat(lock['locked_at']),'ablation before lock')
        audit=json.loads((OUT/f'results/{mode}/FIT_AUDIT.json').read_text())
        require(len(audit)==36 and all(not x['diagnostics']['singular'] and x['diagnostics']['optimizer_code']==0 and not x['diagnostics']['warnings'] for x in audit),'fit diagnostics failed')
    return lock,manifest

def evaluate():
    started=datetime.now(timezone.utc).isoformat(); wall=time.monotonic()
    lock,manifest=check_inputs()
    libs=read(ROOT/'revision/decisions/WP4_S07M/DESIGN_v6.csv')
    require(len(libs)==48 and len({l['donor_id'] for l in libs})==8,'cohort design mismatch')
    groups=sorted({l['flowcell_id'] for l in libs})
    require(groups==lock['bootstrap']['blocks'],'flowcell mismatch')
    for donor in {l['donor_id'] for l in libs}:
        ds=[l for l in libs if l['donor_id']==donor]
        require(sorted(l['bucket'] for l in ds)==['c0','c1','c2','c3','c4','c5'] and len({l['flowcell_id'] for l in ds})==1,'donor design mismatch')
    ix={l['library_id']:i for i,l in enumerate(libs)}
    expected=set(json.loads((ROOT/'revision/inputs/ANALYSIS_POLICY_S07.json').read_text())['expected_taxids'])
    truth={(r['library_id'],r['taxid']):int(r['contained']) for r in read(ROOT/'revision/inputs/TRUTH_PRIMARY_S07.csv')}
    calls={m:{} for m in METHODS}; pred={}; frozen={}; mappings={
        'tdpcs_glmm':WITH,'epi2me_common_train85':COMMON,'epi2me_native_fixed0p5':NATIVE}
    for r in read(ROOT/'revision/wp4/analysis_s07p/evaluation/COMMON_EVALUATION.tsv'):
        source=canonical(r['method'])
        if source not in mappings: continue
        m=mappings[source]; key=r['library_id'],r['taxid']
        require(key not in calls[m],'duplicate frozen call')
        lib=libs[ix[r['library_id']]]
        require(r['flowcell_id']==lib['flowcell_id'] and r['donor_id']==lib['donor_id'],'frozen evaluation join mismatch')
        y=int(lib['bucket']!='c0' and r['taxid'] in expected)
        require(int(r['truth'])==truth.get(key,0)==y,'frozen truth mismatch')
        calls[m][key]=int(r['call'])
    frozen[WITH]=dict(calls[WITH])
    for mode,m in [('precheck',WITH),('ablation',WITHOUT)]:
        rows=read(OUT/f'results/{mode}/OUTER_PREDICTIONS.tsv')
        pred[m]={(r['library_id'],r['taxid']):r for r in rows}
        require(len(pred[m])==len(rows)==5092,'refit universe mismatch')
        calls[m]={k:int(r['trusted']) for k,r in pred[m].items()}
        require(all(int(r['contained'])==truth.get(k,0) for k,r in pred[m].items()),'refit truth mismatch')
        require(all(r['checkpoint']=='full' and r['fold']==libs[ix[k[0]]]['flowcell_id'] for k,r in pred[m].items()),'refit fold mismatch')
    require(calls[WITH]==frozen[WITH],'with-term calls differ from B41 source')
    keys=set(calls[WITH]); require(all(set(v)==keys for v in calls.values()),'paired universe differs')
    for k in keys:
        for field in ('supported','count_1','count_2','union_count','contained','fold'):
            require(pred[WITH][k][field]==pred[WITHOUT][k][field],'ablation changed non-score data '+field)
    counts={m:np.zeros((48,5),int) for m in METHODS}
    changed=[]
    for k in sorted(keys):
        lib=libs[ix[k[0]]]; y=truth.get(k,0)
        for m in METHODS:
            c=calls[m][k]
            require(c in (0,1),'nonbinary call')
            counts[m][ix[k[0]],0 if y and c else 1 if c else 2 if y else 3]+=1
            counts[m][ix[k[0]],4]+=int(c and k[1] not in expected)
        if calls[WITHOUT][k]!=calls[WITH][k]:
            changed.append(dict(library_id=k[0],taxid=k[1],bucket=lib['bucket'],flowcell_id=lib['flowcell_id'],
                truth=y,with_term_call=calls[WITH][k],without_term_call=calls[WITHOUT][k],
                effect_of_removing_term='gain_TP' if y and calls[WITHOUT][k] else 'lose_TP' if y else 'gain_FP' if calls[WITHOUT][k] else 'remove_FP',
                with_probability=float(pred[WITH][k]['predicted_prob']),without_probability=float(pred[WITHOUT][k]['predicted_prob']),
                with_threshold=float(pred[WITH][k]['threshold']),without_threshold=float(pred[WITHOUT][k]['threshold'])))
    if changed: tsv('results/CHANGED_CALLS.tsv',changed)
    else: output('results/CHANGED_CALLS.tsv').write_text('library_id\ttaxid\tbucket\tflowcell_id\ttruth\twith_term_call\twithout_term_call\teffect_of_removing_term\n')
    summaries=[]
    for pop,buckets in POPS.items():
        rows=[r for r in changed if r['bucket'] in buckets]; c=collections.Counter(r['effect_of_removing_term'] for r in rows)
        summaries.append(dict(population=pop,changed_calls=len(rows),**{s:c[s] for s in ('gain_TP','lose_TP','gain_FP','remove_FP')}))
    tsv('results/CHANGED_CALL_SUMMARY.tsv',summaries)
    per=[]; raw=[]
    for m in METHODS:
        for i,l in enumerate(libs):
            require(counts[m][i,0]+counts[m][i,2]==(0 if l['bucket']=='c0' else 11),'positive denominator changed')
            per.append(dict(method=m,**{k:l[k] for k in ('library_id','donor_id','flowcell_id','bucket')},
                **dict(zip(('TP','FP','FN','TN','offpanel_calls'),map(int,counts[m][i])))))
        for pop,buckets in POPS.items():
            total=counts[m][[i for i,l in enumerate(libs) if l['bucket'] in buckets]].sum(axis=0)
            raw.append(dict(method=m,population=pop,**dict(zip(('TP','FP','FN','TN','offpanel_calls'),map(int,total)))))
    tsv('results/PER_LIBRARY_COUNTS.tsv',per); tsv('results/RAW_COUNTS.tsv',raw)
    draws,mult,digest=bootstrap_draws(groups); require(digest==DRAW_HASH==lock['bootstrap']['draws_sha256'],'draw hash mismatch')
    save('results/BOOTSTRAP_DRAWS.json',draws)
    save('results/DRAW_RECEIPT.json',dict(seed=20261129,replicates=10000,blocks=groups,draws_sha256=digest,observed_vector_prepended=True,
        weighting=lock['bootstrap']['weights'],CI=lock['bootstrap']['CI'],fixed_predictions=True,paired=True))
    data={}; metrics=[]
    for m in METHODS:
        ans={}
        for pop,buckets in POPS.items():
            wc=weighted_counts(libs,counts[m],buckets,groups,mult)
            tp,fp,fn,tn,off=wc.T
            for j,metric in enumerate(('TP','FP','FN','TN','offpanel_per_library')): ans[pop,metric]=wc[:,j]
            ans[pop,'calls']=tp+fp; ans[pop,'positive_denominator']=tp+fn; ans[pop,'negative_denominator']=fp+tn
            ans[pop,'recall']=ratio(tp,tp+fn); ans[pop,'PPV']=ratio(tp,tp+fp)
        for metric,(pop,col) in BG.items(): ans['background',metric]=ans[pop,col]
        data[m]=ans
        for (pop,metric),values in ans.items():
            metrics.append(dict(method=m,population=pop,metric=metric,units='fraction' if metric in ('recall','PPV') else 'nominal_count_per_library',**interval(values)))
    paired=[]
    for left,right in CONTRASTS:
        for (pop,metric),v in data[left].items():
            paired.append(dict(left=left,right=right,population=pop,metric=metric,direction='left_minus_right',
                units='fraction' if metric in ('recall','PPV') else 'nominal_count_per_library',**interval(v-data[right][pop,metric])))
    tsv('results/METRICS_CI.tsv',metrics); tsv('results/PAIRED_CONTRASTS_CI.tsv',paired)
    ml={(r['method'],r['population'],r['metric']):r for r in metrics}
    pl={(r['left'],r['right'],r['population'],r['metric']):r for r in paired}
    checked=0; maxerr=0.
    for r in json.loads((ROOT/'revision/port/B41/reuse_regression/release/TRADEOFF_CI.json').read_text()):
        if canonical(r['method'])!='tdpcs_UNFILTERED_ge200': continue
        ref={'epi2me_common_train85':COMMON,'epi2me_native_fixed0p5':NATIVE}[r['reference']]
        for old,new in [(r['own'],ml[WITH,r['population'],r['metric']]),
                        (r['reference_estimate'],ml[ref,r['population'],r['metric']]),
                        (r['paired_delta'],pl[WITH,ref,r['population'],r['metric']])]:
            for field in ('estimate','lower','upper'):
                err=abs(old[field]-new[field]); maxerr=max(maxerr,err)
                require(err<1e-10,'B41 regression mismatch'); checked+=1
    require(checked==216,'incomplete B41 regression')
    kchecked=0
    for r in read(ROOT/'revision/port/K41/results/METRICS_CI.tsv'):
        m={'TDPCS_unfiltered':WITH,COMMON:COMMON,NATIVE:NATIVE}.get(r['method'])
        if m is None: continue
        actual=ml[m,r['population'],r['metric']]
        for field in ('estimate','lower','upper'):
            expected_value=None if r[field] in ('','None','NA') else float(r[field])
            require(actual[field] is None if expected_value is None else abs(actual[field]-expected_value)<1e-10,'K41 metric regression mismatch')
        kchecked+=1
    primary=[r for r in paired if r['left']==WITHOUT and r['right']==WITH and r['population'] in ('c4','c5','c4_c5','cohort') and r['metric'] in ('FN','FP')]
    require(len(primary)==8,'incomplete decision family')
    save('results/DECISION.json',dict(term_helps=verdict(primary,not changed),changed_calls=len(changed),primary_endpoints=primary,
        criteria_source='A1_METHOD_LOCK.json:decision',default_changed=False,matched_background_superiority_claim=False))
    save('results/VALIDATION.json',dict(status='PASS',universe_pairs=len(keys),libraries=48,donors=8,blocks=6,
        with_term_calls_equal_frozen=True,B41_numeric_values_verified=checked,B41_max_abs_error=maxerr,
        K41_metric_CI_rows_verified=kchecked,same_draw_hash=True,same_truth_support_counts_folds=True,
        all_72_fits_converged_nonsingular=True,source_hashes_unchanged=True,method_lock_verified=True))
    check_inputs()
    save('results/EVALUATION_RUN.json',dict(started_at=started,ended_at=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-wall,
        max_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,nice=os.nice(0),threads=1,
        new_classifications=0,model_fits_in_this_evaluation=0,code_sha256=sha(Path(__file__))))
    print(json.dumps(dict(status='PASS',term_helps=verdict(primary,not changed),changed_calls=len(changed),B41_values_verified=checked)))

if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(14_999_999_488,14_999_999_488))
    signal.alarm(1740)
    evaluate()

#!/usr/bin/env python3
"""Frozen PORT-P3 table analysis. No fitting, tuning, classification or network.

External data access is restricted by preflight.Bound to the P2 manifest.
Only the five locked rules and the mandatory unfiltered ablation exist.
"""
import os
for _key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_key] = '1'
import collections
import csv
import itertools
import json
import math
import random
import resource
import sys
import time
from fractions import Fraction
from pathlib import Path
import numpy as np
from guard_v4 import demand, identity, now, sha, unique, atomic_json as save
ROOT = P2 = P3 = None

def configure(project, output):
    global ROOT, P3
    ROOT, P3 = Path(project).resolve(), Path(output).resolve()

AXES = ['B0', 'Boff', 'Boff45', 'Bcohort']
STRATA = ['c4', 'c5', 'c4_c5']
RULES = ['NC4_MIN3', 'S_RATIO2', 'S_RATIO8', 'S_MIN1', 'S_POOL']
ARMS = ['kraken', 'blast', 'dual']
CUTS = [100, 150, 200, 300, 500]
GRID = [0, .00001, .00005, .0001, .0005, .001, .005]
REFS = ['epi2me_'+v+'_'+r for v in ('common','native') for r in ('fixed0p5','train85')]
ANCHORS = ['epi2me_common_train85', 'epi2me_native_fixed0p5']
POPS = dict(c4=['c4'], c5=['c5'], c4_c5=['c4','c5'], c1=['c1'], c2=['c2'], c3=['c3'],
            spiked_c1_c5=['c1','c2','c3','c4','c5'], c0=['c0'], cohort=['c0','c1','c2','c3','c4','c5'])
BGPOP = dict(B0='c0', Boff='spiked_c1_c5', Boff45='c4_c5', Bcohort='cohort')
NO_COUNTEREXAMPLE = 'keine_Dominanz_im_groben_Raster_keine_Kurvenueberlegenheit'
COUNTEREXAMPLE = 'besondere_Effizienz_nicht_gestuetzt'
NA = 'nicht_schaetzbar'
NOTE = 'B0 and every B0 contrast conditional on fixed observed reference controls, donor-matched positives versus external-pool c0; shared-reference uncertainty not fully propagated; not clinical specificity. Report S_POOL completely alongside.'
SCALARS = ['TP','FP','FN','TN','calls','positive_taxon_denominator','negative_taxon_denominator','recall','ppv','Fbeta_0p5','F1','Fbeta_2','MCC','Brier_existing_score_reference']


def safe(value):
    if isinstance(value, dict): return {str(k):safe(v) for k,v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)): return [safe(v) for v in value]
    if isinstance(value, (float, np.floating, Fraction)): return float(value) if math.isfinite(value) else None
    if isinstance(value, np.integer): return int(value)
    if isinstance(value, np.bool_): return bool(value)
    return value


def table(path, rows):
    rows = list(rows)
    path = Path(path).resolve()
    from guard_v4 import check_write
    check_write(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w') as f:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(f, fieldnames=fields, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k:json.dumps(safe(v),ensure_ascii=False,allow_nan=False,separators=(',',':')) if isinstance(v,(dict,list,tuple)) else safe(v) for k,v in r.items()})


def both(name, rows):
    table(P3 / 'results' / (name+'.tsv'), rows)
    save(P3 / 'results' / (name+'.json'), safe(rows))


def ratio(a, b):
    a,b = np.broadcast_arrays(np.asarray(a,dtype=float),np.asarray(b,dtype=float))
    out = np.full(a.shape,np.nan)
    np.divide(a,b,out=out,where=b!=0)
    return out


from negctrl_v4 import gate, control_ids


def named(p2, epi, axis):
    if any(v is None for v in (p2['recall'],epi['recall'],p2[axis],epi[axis])): return None
    return epi['recall']>=p2['recall'] and epi[axis]<=p2[axis]


def full(p2, epi):
    keys=['recall','B0','Boff','cohort_PPV']
    if any(p[k] is None for p in (p2,epi) for k in keys):
        return dict(estimable=False,weak=None,strict=None)
    ds=[(epi[k]-p2[k])*s for k,s in zip(keys,[1,-1,-1,1])]
    weak=all(d>=0 for d in ds)
    return dict(estimable=True,weak=weak,strict=weak and any(d>0 for d in ds))


def row(p2,epi,axis):
    n,s=named(p2,epi,axis),full(p2,epi)
    return dict(named=n,named_verdict=NA if n is None else COUNTEREXAMPLE if n else NO_COUNTEREXAMPLE,
                full=s,full_verdict=NA if not s['estimable'] else COUNTEREXAMPLE if s['weak'] else NO_COUNTEREXAMPLE,
                verdict=NA if n is None else COUNTEREXAMPLE if n or s['weak'] is True else NO_COUNTEREXAMPLE)


def grid_coverage(rows):
    if any(r['named'] is True or r['full']['weak'] is True for r in rows): return 'counterexample'
    if any(r['named'] is None or not r['full']['estimable'] for r in rows): return NA
    return 'complete_without_observed_counterexample_no_curve_superiority'


class CI:
    def __init__(self, libs, reps=10000, seed=20261129):
        self.libs=libs; self.groups=sorted({r['flowcell_id'] for r in libs}); self.reps=reps
        demand(len(self.groups)==6, 'six physical blocks')
        rng=random.Random(seed)
        self.draws=[self.groups]+[rng.choices(self.groups,k=6) for _ in range(reps)]
        self.mult=np.array([[d.count(g) for g in self.groups] for d in self.draws],dtype=float)
        self.draws_sha256=identity(self.draws)

    def counts(self, perlib, include):
        sums=[]; nd=[]
        for g in self.groups:
            donors=collections.defaultdict(list)
            for i,r in enumerate(self.libs):
                if r['bucket'] in include and r['flowcell_id']==g: donors[r['donor_id']].append(i)
            sums.append(sum((np.mean(perlib[ix],axis=0) for ix in donors.values()),np.zeros(perlib.shape[1])))
            nd.append(len(donors))
        return ratio(self.mult@np.asarray(sums), (self.mult@np.asarray(nd))[:,None])

    def interval(self, values, reason='zero_denominator_or_unmatched_draw'):
        values=np.asarray(values,dtype=float)
        demand(values.shape==(self.reps+1,), 'CI dimension')
        v=np.sort(values[1:][np.isfinite(values[1:])]); n=len(v)
        defined=math.isfinite(values[0])
        return dict(estimate=float(values[0]) if defined else None,
                    lower=float(v[math.floor(.025*(n-1))]) if n and defined else None,
                    upper=float(v[math.floor(.975*(n-1))]) if n and defined else None,
                    total_resamples=self.reps,defined_resamples=n,valid_resamples=n,
                    undefined_resamples=self.reps-n,undefined_reason=reason if not defined or n<self.reps else None)


def metrics(counts, pop):
    tp,fp,fn,tn,brier=counts.T
    ans=dict(TP=tp,FP=fp,FN=fn,TN=tn,calls=tp+fp,positive_taxon_denominator=tp+fn,
             negative_taxon_denominator=fp+tn,recall=ratio(tp,tp+fn),ppv=ratio(tp,tp+fp),
             Brier_existing_score_reference=brier)
    for beta,name in ((.5,'Fbeta_0p5'),(1,'F1'),(2,'Fbeta_2')):
        ans[name]=ratio((1+beta**2)*tp,(1+beta**2)*tp+beta**2*fn+fp)
    ans['MCC']=ratio(tp*tn-fp*fn,np.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)))
    if pop=='c0':
        for k in ('recall','Fbeta_0p5','F1','Fbeta_2','MCC'): ans[k]=np.full(len(tp),np.nan)
    return ans


def per_library(keys, calls, truth, scores, libs):
    ix={r['library_id']:i for i,r in enumerate(libs)}
    out=np.zeros((len(libs),5)); ntaxa=np.zeros(len(libs))
    for j,(lib,_) in enumerate(keys):
        i=ix[lib]; y=truth[j]; c=calls[j]
        out[i,0 if y and c else 1 if c else 2 if y else 3]+=1
        out[i,4]+=(scores[j]-y)**2; ntaxa[i]+=1
    out[:,4]=ratio(out[:,4],ntaxa)
    return out


def exact_coordinates(perlib,libs,pop):
    def weighted(buckets,k):
        donors=collections.defaultdict(list)
        for i,r in enumerate(libs):
            if r['bucket'] in buckets:donors[r['donor_id']].append(i)
        if not donors:return None
        return sum((Fraction(sum(int(perlib[i,k]) for i in ix),len(ix)*len(donors)) for ix in donors.values()),Fraction())
    tp=weighted(POPS[pop],0); fn=weighted(POPS[pop],2)
    ctp=weighted(POPS['cohort'],0); cfp=weighted(POPS['cohort'],1)
    return dict(recall=tp/(tp+fn) if tp+fn else None,cohort_PPV=ctp/(ctp+cfp) if ctp+cfp else None,
                **{a:weighted(POPS[p],1) for a,p in BGPOP.items()})


def anchor_decision(p2,epi):
    pairs=[('recall','c4_c5',1),('recall','c4',1),('recall','c5',1),('B0','c4_c5',-1),('Boff','c4_c5',-1),('cohort_PPV','c4_c5',1)]
    if any(p2[p][k] is None or epi[p][k] is None for k,p,s in pairs):return NA
    ok=all((p2[p][k]-epi[p][k])*s>=0 for k,p,s in pairs)
    strict=any((p2['c4_c5'][k]-epi['c4_c5'][k])*s>0 for k,s in [('recall',1),('B0',-1),('Boff',-1)])
    return 'ja' if ok and strict else 'nein'


def aggregate_overall(anchors, guards):
    if any(g=='counterexample' for g in guards.values()):return 'nein','not_supported_observed_grid_counterexample'
    if all(v=='ja' for v in anchors.values()) and all(g== 'complete_without_observed_counterexample_no_curve_superiority' for g in guards.values()):return 'ja','internal_descriptive_advantage'
    passing=[v for v in ('common','native') if anchors[v]=='ja' and guards[v]=='complete_without_observed_counterexample_no_curve_superiority']
    if len(passing)==1 and anchors['native' if passing[0]=='common' else 'common']=='nein':return 'teilweise','partial_reference_dependent'
    if NA in anchors.values() or NA in guards.values():return NA,'not_estimable'
    return 'nein','not_supported'


def method_id(rule,arm,cut):return f'{arm}_{rule}_ge{cut}'


def normalize_universe(rows):
    if isinstance(rows,dict):
        demand(all(len(taxa)==len(set(taxa)) for taxa in rows.values()),'duplicate universe taxon')
        return {lib:set(taxa) for lib,taxa in rows.items()}
    indexed=unique(rows,lambda r:(r['library_id'],r['taxid']),'S15 universe')
    result=collections.defaultdict(set)
    for lib,tax in indexed:result[lib].add(tax)
    return dict(result)


def load_inputs(b,lock):
    libs=b.rows(ROOT/'revision/decisions/WP4_S07M/DESIGN_v6.csv')
    bylib={r['library_id']:r for r in libs}
    den={r['library_id']:int(r['post_host_pre_length']) for r in b.rows(ROOT/'revision/wp5/controls_s09/LIBRARY_DENOMINATORS.tsv')}
    features={};oofs={};common={};unis={}
    for cut in CUTS:
        root=Path(lock['populations']['cutoff_input_roots'][str(cut)])
        common[cut]=unique(b.rows(root/'evaluation/COMMON_EVALUATION.tsv'),lambda r:(r['library_id'],r['taxid'],r['method']),'evaluation')
        upath=root/'evaluation/UNIVERSE.json'
        if str(upath) in b.entries:
            unis[cut]=normalize_universe(b.js(upath)['rows'])
        else:
            unis[cut]={lib:sorted({tax for l,tax,method in common[cut] if l==lib},key=int) for lib in bylib}
        for arm in ARMS:
            features[cut,arm]=unique(b.rows(root/'inputs'/(arm+'.csv')),lambda r:(r['library_id'],r['taxid']),'features')
            oofs[cut,arm]=unique(b.rows(root/'models'/arm/'outer_predictions.csv'),lambda r:(r['library_id'],r['taxid']),'OOF')
    grids={}; epi_paths=[]
    for lib in bylib:
        for view in ('common','native'):
            path=ROOT/'revision/wp4/s07k_v4/reports'/lib/'epi2me'/(view.upper()+'_GROUP_SWEEP.tsv')
            epi_paths.append(str(path))
            for r in b.rows(path):
                k=(lib,r['taxid'],view,float(r['cutoff_fraction']))
                demand(k not in grids, 'duplicate EPI grid')
                grids[k]=int(r['call'])
                if view=='common':
                    count=int(r['estimated_reads']); fraction=float(r['cutoff_fraction'])
                    demand(int(r['common_denominator'])==den[lib] and grids[k]==int(count>0 and count>=fraction*den[lib]),'EPI common predicate')
                else:
                    demand(grids[k]==int(int(r['rule_count'])>round(float(r['cutoff_fraction'])*int(r['denominator']))),'EPI native strict pre-group predicate')
    primary={k:set(v) for k,v in unis[200].items()}
    secondary={k:set(lock['populations']['expected_taxids']) for k in bylib}
    for universe in unis.values():
        for lib,taxa in universe.items():secondary[lib].update(taxa)
    for feat in features.values():
        for lib,tax in feat:secondary[lib].add(tax)
    for lib,tax,view,g in grids:secondary[lib].add(tax)
    # Each retained taxon must have all seven original grid rows in its view.
    for lib,tax,view,g in list(grids):
        demand(all((lib,tax,view,f) in grids for f in GRID),'incomplete EPI taxon grid')
    thresholds=b.js(Path(lock['populations']['cutoff_input_roots']['200'])/'evaluation/TRAINING_THRESHOLDS.json')
    return libs,den,features,oofs,common,grids,primary,secondary,thresholds


def arrays_for_universe(universe,cuts,inputs,lock):
    libs,den,features,oofs,common,grids,primary,secondary,thresholds=inputs
    bylib={r['library_id']:r for r in libs}
    keys=sorted((lib,tax) for lib,taxa in universe.items() for tax in taxa)
    truth=np.array([int(bylib[lib]['bucket']!='c0' and tax in lock['populations']['expected_taxids']) for lib,tax in keys],dtype=int)
    methods={}; audit=[]; comparisons=[]
    for cut in cuts:
        for arm in ARMS:
            feat,oof=features[cut,arm],oofs[cut,arm]
            base=[];scores=[];supported=[]
            for key in keys:
                r=oof.get(key);f=feat.get(key)
                demand(f is None or r is not None,'missing OOF')
                if r is None:
                    base.append(0); scores.append(0.); supported.append(False)
                else:
                    base.append(int(r['trusted']));scores.append(float(r['predicted_prob']));supported.append(r['supported'].lower()=='true')
                c=common[cut].get((*key,arm+'_glmm'))
                demand(c is None or int(c['call'])==base[-1],'base reproduction')
            base=np.asarray(base,dtype=int);scores=np.asarray(scores)
            methods[method_id('UNFILTERED',arm,cut)]=dict(calls=base,scores=scores,rule='UNFILTERED',arm=arm,cut=cut)
            for rule in RULES:
                R=2 if rule=='S_RATIO2' else 8 if rule=='S_RATIO8' else 4
                minimum=1 if rule=='S_MIN1' else 3
                calls=[]
                for j,(lib,tax) in enumerate(keys):
                    cs=control_ids(lib,bylib,rule); ns=den[lib]; nc=sum(den[c] for c in cs)
                    field='count_1' if arm=='kraken' else 'count_2' if arm=='blast' else 'union_count'
                    x=int(feat.get((lib,tax),{}).get(field,0)); xc=sum(int(feat.get((c,tax),{}).get(field,0)) for c in cs)
                    passed=gate(x,ns,xc,nc,R,minimum); call=int(base[j] and passed);calls.append(call)
                    audit.append(dict(rule_id=rule,classifier_arm=arm,length_cutoff_bp=cut,library_id=lib,taxid=tax,truth=int(truth[j]),
                                      control_ids=cs,x_s=x,N_s=ns,x_C=xc,N_C=nc,R=R,min_count=minimum,
                                      sample_rate=(x+.5)/(ns+1),control_rate=(xc+.5)/(nc+1),enrichment=(x+.5)*(nc+1)/((xc+.5)*(ns+1)),
                                      feature_present=(lib,tax) in feat,oof_present=(lib,tax) in oof,supported=supported[j],
                                      score_placeholder=(lib,tax) not in oof,stored_model_score=float(scores[j]),base_model_call=int(base[j]),
                                      gate_passed=passed,call=call,veto_reason='base_model_negative' if not base[j] else 'min_count' if x<minimum else 'enrichment' if not passed else 'retained'))
                methods[method_id(rule,arm,cut)]=dict(calls=np.asarray(calls),scores=scores,rule=rule,arm=arm,cut=cut)
    zeros=np.zeros(len(keys))
    for ref in REFS:
        calls=np.array([int(common[200].get((lib,tax,ref),{}).get('call',0)) for lib,tax in keys])
        methods[ref]=dict(calls=calls,scores=zeros,rule='original_EPI2ME',arm=None,cut=200)
    for view in ('common','native'):
        for f in GRID:
            name=f'epi2me_{view}_grid_{f:g}'
            methods[name]=dict(calls=np.array([grids.get((lib,tax,view,f),0) for lib,tax in keys]),scores=zeros,
                               rule='EPI2ME_grid',arm=None,cut=200,view=view,fraction=f)
    # Check every frozen original anchor against its saved, unchanged grid threshold.
    for ref in REFS:
        view=ref.split('_')[1]
        for j,(lib,tax) in enumerate(keys):
            if ref.endswith('fixed0p5'): f=.005
            else:
                ts=[r for r in thresholds if r['method']=='epi2me_'+view and r['outer_test']==bylib[lib]['flowcell_id']]
                demand(len(ts)==1,'missing frozen EPI threshold')
                f=ts[0]['threshold']
            expected=grids.get((lib,tax,view,float(f)),0) if f is not None else 0
            demand(methods[ref]['calls'][j]==expected,'frozen original EPI call reproduction '+ref)
    return keys,truth,methods,audit


def analyze(scope,cuts,universe,inputs,lock):
    libs=inputs[0];ci=CI(libs)
    keys,truth,methods,audit=arrays_for_universe(universe,cuts,inputs,lock)
    for r in audit:
        r.update(base_call=r['base_model_call'],control_gate=r['gate_passed'],nc4_call=r['call'],
                 status='evaluable',low_support=r['x_s']<3,control_reference_reads=r['N_C'],
                 control_pool_size=len(r['control_ids']),sample_pseudocount_fraction=1/(2*r['x_s']+1),
                 control_pseudocount_fraction=1/(2*r['x_C']+1))
    out=P3/'results'/scope;out.mkdir(exist_ok=True)
    table(out/'CALLS_AND_VETO_REASONS.tsv',audit)
    table(out/'CONTROL_SAMPLE_TAXON_COMPARISON.tsv',audit)
    del audit
    stats={};points={};pl={}; metric_rows=[];perlib_rows=[];donor_rows=[]
    for name,m in methods.items():
        perlib=per_library(keys,m['calls'],truth,m['scores'],libs);pl[name]=perlib
        is_epi=name.startswith('epi2me_')
        if is_epi:perlib[:,4]=np.nan
        stats[name]={};points[name]={p:exact_coordinates(perlib,libs,p) for p in STRATA}
        for pop,buckets in POPS.items():
            values=metrics(ci.counts(perlib,buckets),pop);stats[name][pop]=values
            included=[i for i,r in enumerate(libs) if r['bucket'] in buckets]
            nlibs=len(included); nd=len({libs[i]['donor_id'] for i in included}); nb=len({libs[i]['flowcell_id'] for i in included})
            raw=np.sum(perlib[included,:4],axis=0)
            for metric,v in values.items():
                reason='not_applicable_c0' if pop=='c0' and metric in ('recall','Fbeta_0p5','F1','Fbeta_2','MCC') else 'no_probability_for_EPI2ME' if is_epi and metric=='Brier_existing_score_reference' else 'zero_denominator_or_degenerate_MCC'
                metric_rows.append(dict(evaluation_universe=scope,method=name,rule_id=m['rule'],classifier_arm=m['arm'],length_cutoff_bp=m['cut'],
                                        population=pop,metric=metric,libraries=nlibs,donors=nd,blocks=nb,raw_TP=int(raw[0]),raw_FP=int(raw[1]),raw_FN=int(raw[2]),raw_TN=int(raw[3]),
                                        Brier_role='unchanged_saved_model_score_reference_not_postfilter_probability; absent candidates explicitly placeholder=0' if metric=='Brier_existing_score_reference' else None,
                                        B0_conditionality_note=NOTE if pop=='c0' else None,**ci.interval(v,reason)))
        for i,lib in enumerate(libs):
            perlib_rows.append(dict(method=name,**lib,TP=int(perlib[i,0]),FP=int(perlib[i,1]),FN=int(perlib[i,2]),TN=int(perlib[i,3]),calls=int(perlib[i,0]+perlib[i,1]),
                                    Brier_existing_score_reference=safe(perlib[i,4])))
        for pop,buckets in POPS.items():
            for donor in sorted({r['donor_id'] for r in libs}):
                ix=[i for i,r in enumerate(libs) if r['donor_id']==donor and r['bucket'] in buckets]
                if ix:
                    vals=np.mean(perlib[ix,:4],axis=0)
                    donor_rows.append(dict(method=name,population=pop,donor_id=donor,flowcell_id=libs[ix[0]]['flowcell_id'],libraries=len(ix),**dict(zip(['TP','FP','FN','TN'],vals))))
        print(scope,'metrics',name,flush=True)
    for axis,pop in BGPOP.items():
        for name in methods:
            metric_rows.append(dict(evaluation_universe=scope,method=name,population=pop,metric=axis,B0_conditionality_note=NOTE if axis=='B0' else None,**ci.interval(stats[name][pop]['FP'])))
    table(out/'PER_LIBRARY_COUNTS.tsv',perlib_rows);table(out/'DONOR_FOLD_COUNTS.tsv',donor_rows)
    save(out/'METRICS_CI.json',safe(metric_rows));table(out/'METRICS_CI.tsv',metric_rows)
    contrasts=[];module=[]
    def contrast(left,right,kind):
        for pop in POPS:
            for metric in SCALARS:
                reason='not_applicable_c0' if pop=='c0' and metric in ('recall','Fbeta_0p5','F1','Fbeta_2','MCC') else 'no_probability_for_EPI2ME' if metric=='Brier_existing_score_reference' and (left.startswith('epi2me_') or right.startswith('epi2me_')) else 'zero_denominator_or_degenerate_MCC'
                contrasts.append(dict(evaluation_universe=scope,left=left,right=right,contrast_kind=kind,population=pop,metric=metric,
                                      B0_conditionality_note=NOTE if pop=='c0' else None,**ci.interval(stats[left][pop][metric]-stats[right][pop][metric],reason)))
        for axis,pop in BGPOP.items():
            contrasts.append(dict(evaluation_universe=scope,left=left,right=right,contrast_kind=kind,population=pop,metric=axis,
                                  B0_conditionality_note=NOTE if axis=='B0' else None,**ci.interval(stats[left][pop]['FP']-stats[right][pop]['FP'])))
    corrected=[n for n,m in methods.items() if m['rule'] in RULES]
    references=[n for n in methods if n.startswith('epi2me_')]
    for name in corrected:
        m=methods[name];base=method_id('UNFILTERED',m['arm'],m['cut'])
        for ref in [base]+references:contrast(name,ref,'own_unfiltered_ablation' if ref==base else 'EPI2ME')
        for pop in POPS:
            a,base_stats=stats[name][pop],stats[base][pop]
            fields=dict(removed_nominal_TP=base_stats['TP']-a['TP'],removed_nominal_FP=base_stats['FP']-a['FP'],
                        absolute_burden_delta=a['FP']-base_stats['FP'],relative_burden_reduction=ratio(base_stats['FP']-a['FP'],base_stats['FP']),
                        recall_delta_vs_unfiltered=a['recall']-base_stats['recall'])
            for metric,values in fields.items():
                module.append(dict(evaluation_universe=scope,method=name,baseline=base,population=pop,metric=metric,**ci.interval(values)))
        print(scope,'contrasts',name,flush=True)
    for cut in cuts:
        for rule in RULES+['UNFILTERED']:
            for arm in ('kraken','blast'):
                if 'dual' in ARMS and arm in ARMS: contrast(method_id(rule,'dual',cut),method_id(rule,arm,cut),'dual_minus_single_arm')
    for a,b in itertools.combinations(cuts,2):
        for rule in RULES+['UNFILTERED']:
            for arm in ARMS:contrast(method_id(rule,arm,b),method_id(rule,arm,a),'longer_minus_shorter_cutoff')
    save(out/'PAIRED_CONTRASTS_CI.json',safe(contrasts));table(out/'PAIRED_CONTRASTS_CI.tsv',contrasts)
    save(out/'MODULE_EFFECT_CI.json',safe(module));table(out/'MODULE_EFFECT_CI.tsv',module)
    del contrasts
    grid_rows=[];endpoints=[];grid_aggregates=[]
    for name in corrected:
        m=methods[name];own_rows=[];guard_states={};anchor_results={};anchor_effects={}
        role='primary' if scope=='primary_frozen_ge200' and name=='dual_NC4_MIN3_ge200' else 'secondary'
        for ref in REFS:
            anchor_results[ref]=anchor_decision(points[name],points[ref])
            effects={}
            for coord,pop,key in [('recall_c4_c5','c4_c5','recall'),('recall_c4','c4','recall'),('recall_c5','c5','recall'),('B0','c0','FP'),('Boff','spiked_c1_c5','FP'),('cohort_PPV','cohort','ppv')]:
                effects[coord]=ci.interval(stats[name][pop][key]-stats[ref][pop][key])
            anchor_effects[ref]=effects
        for view in ('common','native'):
            view_rows=[]
            for f in GRID:
                ref=f'epi2me_{view}_grid_{f:g}'
                for pop in STRATA:
                    p,e=points[name][pop],points[ref][pop]
                    effects={'recall':ci.interval(stats[name][pop]['recall']-stats[ref][pop]['recall']),
                             'cohort_PPV':ci.interval(stats[name]['cohort']['ppv']-stats[ref]['cohort']['ppv'])}
                    for axis,bpop in BGPOP.items():effects[axis]=ci.interval(stats[name][bpop]['FP']-stats[ref][bpop]['FP'])
                    for axis in AXES:
                        r=row(p,e,axis);view_rows.append(r)
                        reasons=[]
                        if r['named'] is None:reasons.append('undefined_named_recall_or_burden')
                        if not r['full']['estimable']:reasons.append('undefined_full_coordinate')
                        gr=dict(evaluation_universe=scope,rule_id=m['rule'],classifier_arm=m['arm'],length_cutoff_bp=m['cut'],method_role=role,
                                reference=ref,view=view,cutoff_fraction=f,recall_stratum=pop,background_axis=axis,P2_point=safe(p),EPI_point=safe(e),effects=effects,
                                delta_named_burden=effects[axis],control_weakly_dominates_named_axes=r['named'],named_axis_verdict=r['named_verdict'],
                                control_safety_dominance=dict(**r['full'],undefined_reason=None if r['full']['estimable'] else 'undefined_full_coordinate'),
                                full_coordinate_verdict=r['full_verdict'],verdict=r['verdict'],estimability_reasons=reasons,B0_conditionality_note=NOTE)
                        grid_rows.append(gr);own_rows.append(gr)
            guard_states[view]=grid_coverage(view_rows)
            for pop in STRATA:
                for axis in AXES:
                    rs=[r for r in own_rows if r['view']==view and r['recall_stratum']==pop and r['background_axis']==axis]
                    grid_aggregates.append(dict(evaluation_universe=scope,method=name,view=view,recall_stratum=pop,background_axis=axis,
                                                named_axis_verdict=COUNTEREXAMPLE if any(r['control_weakly_dominates_named_axes'] is True for r in rs) else NA if any(r['control_weakly_dominates_named_axes'] is None for r in rs) else NO_COUNTEREXAMPLE,
                                                counterexample_ids=[r['reference'] for r in rs if r['control_weakly_dominates_named_axes'] is True],
                                                undefined_ids=[r['reference'] for r in rs if r['control_weakly_dominates_named_axes'] is None],
                                                full_counterexample_ids=[r['reference'] for r in rs if r['control_safety_dominance']['weak'] is True],
                                                full_undefined_ids=[r['reference'] for r in rs if not r['control_safety_dominance']['estimable']],
                                                named_rows=len(rs),B0_conditionality_note=NOTE))
        meaningful={v:anchor_results[f'epi2me_{v}_'+('train85' if v=='common' else 'fixed0p5')] for v in ('common','native')}
        overall,reason=aggregate_overall(meaningful,guard_states)
        per_view={}
        for view in ('common','native'):
            per_view[view]='nein' if guard_states[view]=='counterexample' or meaningful[view]=='nein' else NA if meaningful[view]==NA or guard_states[view]==NA else 'ja'
        uncertainty='uncertainty_unavailable' if any(e['lower'] is None for ref in ANCHORS for e in anchor_effects[ref].values()) else 'uncertain' if any((e['upper']>0 if k in ('B0','Boff') else e['lower']<0) for ref in ANCHORS for k,e in anchor_effects[ref].items()) else 'favorable_marginal_intervals_still_exploratory'
        anchor_only='advantage_only_against_two_original_anchors' if all(v=='ja' for v in meaningful.values()) else 'not_estimable' if NA in meaningful.values() else 'partial_reference_dependent_only_against_original_anchor' if list(meaningful.values()).count('ja')==1 else 'not_supported'
        endpoints.append(dict(evaluation_universe=scope,method=name,rule_id=m['rule'],classifier_arm=m['arm'],length_cutoff_bp=m['cut'],method_role=role,
                              anchor_only_verdict=anchor_results,anchor_only_overall=anchor_only,anchor_effects=anchor_effects,grid_guards=guard_states,
                              unrestricted_overall=overall,overall_reason=reason,advantage_vs_epi2me_common=per_view['common'],advantage_vs_epi2me_native=per_view['native'],
                              uncertainty=uncertainty,observed_counterexample_rows=sum(r['control_weakly_dominates_named_axes'] is True or r['control_safety_dominance']['weak'] is True for r in own_rows),
                              named_tests=len(own_rows),full_tests=len(own_rows)//4,B0_conditionality_note=NOTE))
    keyfields=lock['reporting']['grid_contract']['row_key']
    demand(len(grid_rows)==len(corrected)*168==len({tuple(r[k] for k in keyfields) for r in grid_rows}),'missing/duplicate grid key')
    for name,data in [('GRID_DOMINANCE',grid_rows),('ENDPOINT_VERDICTS',endpoints),('GRID_AGGREGATES',grid_aggregates)]:
        save(out/(name+'.json'),safe(data));table(out/(name+'.tsv'),data)
    full_rows=[{k:v for k,v in r.items() if k not in ('background_axis','delta_named_burden','control_weakly_dominates_named_axes','named_axis_verdict','verdict')} for r in grid_rows if r['background_axis']=='B0']
    demand(len(full_rows)==len(corrected)*42,'full grid test cardinality')
    save(out/'FULL_GRID_DOMINANCE.json',safe(full_rows));table(out/'FULL_GRID_DOMINANCE.tsv',full_rows)
    save(out/'UNDEFINED_DRAWS.json',[r for r in metric_rows if r['undefined_resamples'] or r['estimate'] is None])
    save(out/'UNIVERSE.json',dict(rows={k:sorted(v,key=int) for k,v in universe.items()},key_count=len(keys),preserves_primary=(scope=='primary_frozen_ge200')))
    save(out/'DRAW_RECEIPT.json',dict(clusters=ci.groups,replicates=ci.reps,seed=20261129,draws_sha256=ci.draws_sha256,
                                   counts_equal_donors_equal_libraries=True,re_pair_controls_per_draw=False,refit=False,retune=False))
    return endpoints,len(grid_rows)


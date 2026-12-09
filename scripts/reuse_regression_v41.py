"""Read-only 48-library regression and paired FN/FP report; no fits/searches."""
import csv
import json
import math
from pathlib import Path
import time
from guard_v4 import demand, sha, atomic_json, table, Bound, NAME
from legacy_adapter import canonical, historical_arm
from contracts_v4 import binary
from negctrl_v4 import compare
from p4_v41 import validate_lock, predict
from runtime_log import measure_python


def equal_counts(actual, expected, method_key='method'):
    def index(rows):
        from guard_v4 import unique
        indexed=unique(rows,lambda r:(canonical(r[method_key]),r['library_id']),'regression key')
        return {key:tuple(int(r[k]) for k in ('TP','FP','FN','TN')) for key,r in indexed.items()}
    a,b=index(actual),index(expected)
    demand(a == b, 'per-library TP/FP/FN/TN regression mismatch')
    return len(a)


def equal_intervals(actual,expected,keyfields,tolerance=1e-12):
    from guard_v4 import unique
    key=lambda r:tuple(r[k] for k in keyfields)
    a,b=unique(actual,key,'interval'),unique(expected,key,'expected interval')
    demand(a.keys()==b.keys(),'CI key mismatch')
    maxerr=0.
    for key in a:
        for field in ('estimate','lower','upper'):
            x,y=a[key][field],b[key][field]
            if x in (None,'') or y in (None,''):
                demand(x in (None,'') and y in (None,''),'CI NA mismatch')
            else:
                err=abs(float(x)-float(y));maxerr=max(maxerr,err)
                demand(err<=tolerance,'CI numeric mismatch')
    return dict(rows=len(a),maximum_absolute_error=maxerr,absolute_tolerance=tolerance)


def tradeoff(libs, keys, truth, methods):
    """FN and FP per library, equally weighted donors; paired fixed draws."""
    from legacy_adapter.report_v4 import CI, per_library
    ci=CI(libs)
    per={name:per_library(keys,m['calls'],truth,m['scores'],libs) for name,m in methods.items()}
    rows=[]
    from legacy_adapter.report_v4 import POPS
    for name in methods:
        if name.startswith('epi2me_'):continue
        for ref in ('epi2me_common_train85','epi2me_native_fixed0p5'):
            for pop in ('c4','c5','c4_c5','c0','spiked_c1_c5','cohort'):
                left,right=ci.counts(per[name],POPS[pop]),ci.counts(per[ref],POPS[pop])
                for metric,col in (('FN',2),('FP',1)):
                    rows.append(dict(method=canonical(name),reference=ref,population=pop,metric=metric,
                        own=ci.interval(left[:,col]),reference_estimate=ci.interval(right[:,col]),
                        paired_delta=ci.interval(left[:,col]-right[:,col]),unit='calls per library; equal donors within stratum'))
    return rows,per,ci


def render_tradeoff(out,rows):
    selected=[r for r in rows if '_UNFILTERED_' in r['method'] and r['population'] in ('c4','c5','cohort')]
    def fmt(c):return 'NA' if c['estimate'] is None else f"{c['estimate']:.4f} [{c['lower']:.4f}; {c['upper']:.4f}]"
    labels={'tdpcs':'TDPCS','kraken':'Kraken2-Arm','blast':'BLASTn-Arm'}
    lines=[NAME+' — Zielkonflikt','',
        'Ungefilterte TDPCS-Union mit vorhandenem Read-Konkordanzterm; Kontrollvergleich annotiert standardmäßig.',
        'FN und FP werden getrennt berichtet. Negative Δ bedeuten weniger Fehler als die Referenz.',
        'Die Tabelle prüft die Richtung an den Originalankern. Sie belegt keine Überlegenheit bei gematchtem Hintergrund.','',
        '| Methode | Referenz | Population | Fehler | Eigene [95%-CI] | Δ eigene − Referenz [gepaartes 95%-CI] |',
        '| --- | --- | --- | --- | --- | --- |']
    for r in selected:
        label=labels.get(r['method'].split('_')[0],r['method'])
        lines.append(f"| {label} | {r['reference']} | {r['population']} | {r['metric']} | {fmt(r['own'])} | {fmt(r['paired_delta'])} |")
    def get(method,ref,pop,metric):
        return next(r['paired_delta'] for r in rows if r['method']==method and r['reference']==ref and r['population']==pop and r['metric']==metric)
    summary={}
    for arm in labels:
        method=arm+'_UNFILTERED_ge200'
        conditions={
            'fewer_FN_than_common_c4':get(method,'epi2me_common_train85','c4','FN')['estimate']<0,
            'fewer_FN_than_common_c5':get(method,'epi2me_common_train85','c5','FN')['estimate']<0,
            'more_FP_than_common_cohort':get(method,'epi2me_common_train85','cohort','FP')['estimate']>0,
            'fewer_FP_than_native_cohort':get(method,'epi2me_native_fixed0p5','cohort','FP')['estimate']<0}
        summary[labels[arm]]=conditions
        lines+=['',labels[arm]+': '+('; '.join(k+'='+str(v) for k,v in conditions.items()))+'.']
    lines+=['','10.000 identische gepaarte Ziehungen aus sechs physischen Flowcell-Blöcken, Seed 20261129; feste Vorhersagen, keine Fits/Schwellenwahl. Gleiches Donorgewicht und Librarygewicht innerhalb Donor/Stratum; punktweise Perzentilintervalle.',
        'Gemeinsame beobachtete c0-Referenzen bleiben fest. Ihre zusätzliche Unsicherheit wird nicht vollständig propagiert. Acht Donoren, untersuchte Kohorte und nominale Spike-in-Labels; keine klinische Spezifität oder externe Bestätigung.',
        'NC4_MIN3 und P4_NESTED_NC sind optionale Entscheidungen; ungünstige P3/P4-Befunde bleiben im Kontrollbericht sichtbar.']
    (out/'TRADEOFF_REPORT.md').write_text('\n'.join(lines)+'\n')
    atomic_json(out/'TRADEOFF_SUMMARY.json',summary)
    return summary


def run(conf,out):
    import numpy as np
    from legacy_adapter import benchmark_preflight_v4 as pre, report_v4 as report
    b=conf['benchmark']; project=Path(b['project_root']); started=time.monotonic()
    demand(sha(b['science_lock'])==b['science_lock_sha256'],'P3 lock hash mismatch')
    lock=json.loads(Path(b['science_lock']).read_text())
    demand(sha(b['manifest'])==lock['input_manifest']['sha256'],'P3 manifest identity mismatch')
    demand(lock['primary_rule']['R']==4 and lock['primary_rule']['min_count']==3,'NC4 parameter mismatch')
    demand(sha(b['p4_lock'])==b['p4_lock_sha256'],'P4 lock hash mismatch')
    p4lock=json.loads(Path(b['p4_lock']).read_text());choices=validate_lock(p4lock)
    expected_paths=[Path(b['p3_results'])/scope/(name+'.tsv')
        for scope in ('primary_frozen_ge200','secondary_common_five_cutoff')
        for name in ('PER_LIBRARY_COUNTS','METRICS_CI','PAIRED_CONTRASTS_CI','MODULE_EFFECT_CI')]
    expected_paths += [Path(b['p4_results'])/n for n in ('CALLS.tsv','PER_LIBRARY_COUNTS.tsv','METRICS_CI.tsv','CONTRASTS_CI.tsv')]
    expected_paths += [Path(b['k41_results'])/'PAIRED_CONTRASTS_CI.tsv']
    expected_hashes={str(p):sha(p) for p in expected_paths}
    producer_hashes={str(p.relative_to(Path(__file__).parent)):sha(p) for p in Path(__file__).parent.rglob('*.py')}
    atomic_json(out/'SOURCE_SNAPSHOT.json',dict(expected_tables=expected_hashes,producer_sha256=producer_hashes))
    # Independently rehash every pre-lock input: no import/execution of historical code.
    for entry in p4lock['input_and_code_manifest']+p4lock['final_model_artifacts']:
        demand(sha(entry['path'])==entry['sha256'],'P4 pre-lock source drift: '+entry['path'])
    raw=out/'adapter_raw'; raw.mkdir()
    pre.configure(project,raw,b['science_lock'],b['manifest'])
    with measure_python(out,'hash_ID_fold_gates'):pre.run()
    bound=pre.Bound();bound.verify_all()
    report.configure(project,raw)
    with measure_python(out,'P3_full_frozen_replay'):
        inputs=report.load_inputs(bound,lock)
        (raw/'results').mkdir(exist_ok=True)
        ends,n=report.analyze('primary_frozen_ge200',[200],inputs[6],inputs,lock)
        more,m=report.analyze('secondary_common_five_cutoff',report.CUTS,inputs[7],inputs,lock)
        report.both('ENDPOINT_VERDICTS',ends+more)
    # Baseline counts: exact primary + all secondary rules and arms.
    checks=[]
    for scope in ('primary_frozen_ge200','secondary_common_five_cutoff'):
        with (raw/'results'/scope/'PER_LIBRARY_COUNTS.tsv').open() as f:actual=list(csv.DictReader(f,delimiter='\t'))
        expected_path=Path(b['p3_results'])/scope/'PER_LIBRARY_COUNTS.tsv'
        with expected_path.open() as f:expected=list(csv.DictReader(f,delimiter='\t'))
        checks.append(dict(scope=scope,exact_per_library_keys=equal_counts(actual,expected),expected_sha256=sha(expected_path)))
    # Fixed-double tolerance is declared before the comparison, never tuned to results.
    interval_checks=[]
    for scope in ('primary_frozen_ge200','secondary_common_five_cutoff'):
        for name,key in [('METRICS_CI',('method','population','metric')),
                         ('PAIRED_CONTRASTS_CI',('left','right','population','metric')),
                         ('MODULE_EFFECT_CI',('method','population','metric'))]:
            def read(path):
                with Path(path).open() as f:return list(csv.DictReader(f,delimiter='\t'))
            actual=read(raw/'results'/scope/(name+'.tsv'))
            expected=read(Path(b['p3_results'])/scope/(name+'.tsv'))
            interval_checks.append(dict(scope=scope,table=name,**equal_intervals(actual,expected,key)))
    libs,den,features,oofs=inputs[:4]; by={r['library_id']:dict(r,control_material='unspiked_whole_blood' if r['bucket']=='c0' else 'spiked_whole_blood') for r in libs}
    keys,truth,methods,audit=report.arrays_for_universe(inputs[6],[200],inputs,lock)
    # Carry every mandatory annotation through the same public control functions.
    annotations=[];p4audits=[]
    with measure_python(out,'NC_annotation_and_P4_locked_prediction'):
        for arm in conf['arms']:
            old=historical_arm(arm);fs=features[200,old];oo=oofs[200,old]
            nested={l:{t:{k:int(v) if k in ('count_1','count_2','union_count') else v for k,v in row.items()} for (lib,t),row in fs.items() if lib==l} for l in by}
            p4calls=[]
            for lib,tax in keys:
                prediction=oo.get((lib,tax),dict(trusted=0,supported=False,predicted_prob=0,threshold='Inf'))
                row=compare(lib,tax,arm,200,by,den,nested,prediction)
                demand(row['status']=='evaluable','unexpected NC not evaluable')
                choice=choices[by[lib]['flowcell_id'],arm]
                p4=predict(choice,row,fs.get((lib,tax)),float(prediction['predicted_prob']),binary(prediction['supported']))
                row.update(p4,p4_status='evaluable',p4_variant=choice['variant'],p4_threshold=choice['threshold'],
                           p4_lock_sha256=b['p4_lock_sha256'],truth=int(by[lib]['bucket']!='c0' and tax in lock['populations']['expected_taxids']),
                           bucket=by[lib]['bucket'],decision_mode=conf['control_mode'],selected_rule=conf['control_rule'])
                row['final_call'] = row['base_call'] if conf['control_mode']=='annotate' else row['nc4_call'] if conf['control_rule']=='NC4_MIN3' else row['p4_call']
                annotations.append(row);p4calls.append(p4['p4_call'])
                p4audits.append(dict(method='P4_'+arm,library_id=lib,taxid=tax,call=p4['p4_call'],score=p4['p4_score'],supported=p4['p4_supported']))
            methods['P4_'+old]=dict(calls=np.array(p4calls),scores=np.zeros(len(keys)))
    # Gate/call audit against every original P3 primary rule row.
    source=Path(b['p3_results'])/'primary_frozen_ge200/CALLS_AND_VETO_REASONS.tsv'
    with source.open() as f:expected={ (canonical(r['classifier_arm']),r['library_id'],r['taxid']):r for r in csv.DictReader(f,delimiter='\t') if r['rule_id']=='NC4_MIN3'}
    for r in annotations:
        e=expected.pop((r['arm'],r['library_id'],r['taxid']))
        demand((r['base_call'],r['nc4_call'],r['control_gate'])==(int(e['base_model_call']),int(e['call']),binary(e['gate_passed'])),'P3 annotation regression')
    demand(not expected,'P3 annotation keys incomplete')
    source=Path(b['p4_results'])/'CALLS.tsv'
    with source.open() as f:expected={(canonical(r['method']),r['library_id'],r['taxid']):r for r in csv.DictReader(f,delimiter='\t')}
    maxerr=0.
    for r in p4audits:
        e=expected.pop((r['method'],r['library_id'],r['taxid']))
        demand(r['call']==int(e['call']) and r['supported']==binary(e['supported']),'P4 call/support regression')
        if r['score'] is not None:
            err=abs(r['score']-float(e['score']));maxerr=max(maxerr,err)
            demand(err<1e-10,'P4 score regression')
    demand(not expected,'P4 audit keys incomplete')
    table(out/'NC_ANNOTATIONS.tsv',annotations)
    table(out/'P4_LOCKED_CALLS.tsv',p4audits)
    with measure_python(out,'paired_FN_FP_report'):
        rows,per,ci=tradeoff(libs,keys,truth,methods)
        summary=render_tradeoff(out,rows)
        atomic_json(out/'TRADEOFF_CI.json',rows)
        table(out/'TRADEOFF_CI.tsv',rows)
    # Independently produced K41 intervals check all unfiltered FN/FP contrasts.
    with (Path(b['k41_results'])/'PAIRED_CONTRASTS_CI.tsv').open() as f:
        k41=list(csv.DictReader(f,delimiter='\t'))
    names={'TDPCS_unfiltered':'tdpcs_UNFILTERED_ge200','Kraken2_Arm':'kraken_UNFILTERED_ge200','BLASTn_Arm':'blast_UNFILTERED_ge200'}
    expected=[dict(r,left=names[r['left']],right=r['right'].lower().replace('epi2me','epi2me')) for r in k41
              if r['left'] in names and r['metric'] in ('FN','FP') and r['population'] in ('c4','c5','c4_c5','c0','spiked_c1_c5','cohort')]
    actual=[dict(left=r['method'],right=r['reference'],population=r['population'],metric=r['metric'],**r['paired_delta']) for r in rows if '_UNFILTERED_' in r['method']]
    interval_checks.append(dict(source='K41 separate FN/FP contrasts',**equal_intervals(actual,expected,('left','right','population','metric'))))
    p4counts=[]
    for name,counts in per.items():
        if name.startswith('P4_'):
            p4counts.extend(dict(method=canonical(name),library_id=l['library_id'],**dict(zip(('TP','FP','FN','TN'),map(int,counts[i,:4])))) for i,l in enumerate(libs))
    with (Path(b['p4_results'])/'PER_LIBRARY_COUNTS.tsv').open() as f:expected=[r for r in csv.DictReader(f,delimiter='\t') if r['method'].startswith('P4_')]
    p4n=equal_counts(p4counts,expected)
    table(out/'P4_PER_LIBRARY_COUNTS.tsv',p4counts)
    # Public P3 tables use canonical method/arm identifiers; raw bytes remain in adapter_raw.
    from legacy_adapter.benchmark_report_v4 import export
    export(raw,report.ARMS)
    for scope in ('primary_frozen_ge200','secondary_common_five_cutoff'):
        src=raw/'results'/scope
        for name in ('PER_LIBRARY_COUNTS','METRICS_CI','PAIRED_CONTRASTS_CI','MODULE_EFFECT_CI','ENDPOINT_VERDICTS'):
            path=src/(name+'.tsv')
            with path.open() as f:data=list(csv.DictReader(f,delimiter='\t'))
            table(out/'results'/scope/(name+'.tsv'),canonical(data))
    # P4 FN/FP intervals from exact reproduced per-library calls.
    with (Path(b['p4_results'])/'METRICS_CI.tsv').open() as f:p4metrics=list(csv.DictReader(f,delimiter='\t'))
    actual=[];expected=[]
    from legacy_adapter.report_v4 import POPS
    for row in p4metrics:
        if row['method'].startswith('P4_') and row['metric'] in ('FN','FP'):
            vals=ci.counts(per[row['method']],POPS[row['population']])
            actual.append(dict(method=row['method'],population=row['population'],metric=row['metric'],**ci.interval(vals[:,2 if row['metric']=='FN' else 1])))
            expected.append(row)
    interval_checks.append(dict(source='P4 FN/FP marginal intervals',**equal_intervals(actual,expected,('method','population','metric'))))
    # Rehash verified sources after use, beyond mtime-only checks.
    with measure_python(out,'final_input_hashes'):
        for p,e in bound.entries.items():demand(sha(p)==e['sha256'],'source changed during regression')
    for p,digest in expected_hashes.items():demand(sha(p)==digest,'expected table changed during regression')
    demand(producer_hashes=={str(p.relative_to(Path(__file__).parent)):sha(p) for p in Path(__file__).parent.rglob('*.py')},'producer changed during regression')
    receipt=dict(interval_checks=interval_checks,expected_tables_unchanged=True,producer_sources_unchanged=True,result='PASS',p3_p4_baselines_reproduced=True,checks=checks,p4_per_library_keys=p4n,
        annotation_rows=len(annotations),P4_max_abs_score_error=maxerr,seconds=time.monotonic()-started,
        new_classifications=0,new_fits=0,paired_draws_sha256=ci.draws_sha256,blocks=ci.groups,
        p3_named_grid_rows=n+m,p3_full_grid_tests=(n+m)//4,tradeoff_summary=summary)
    atomic_json(out/'REGRESSION_RESULT.json',receipt)
    return 'RESULTS_COMPLETE'

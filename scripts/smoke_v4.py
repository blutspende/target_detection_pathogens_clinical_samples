#!/usr/bin/env python3
"""Small synthetic end-to-end reuse/report smoke plus optional 200-read retained view.

Never launches a classifier, fits a model or evaluates the full biological run.
All smoke artifacts are restricted to revision/port/B41/smoke.
"""
import argparse
import csv
import itertools
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from guard_v4 import ROOT, PB, new_output, limits, atomic_json, sha, Bound, demand


def mini_retained(source, out):
    from import_v4_evidence import RETAIN, load_retained
    from evidence import write_ledger
    source=Path(source).resolve()
    out.mkdir()
    conf=json.loads((source/'resolved_config.json').read_text())
    with (source/'evidence.csv').open() as f:
        rows=list(itertools.islice(csv.DictReader(f),200))
    demand(rows,'empty mini source')
    atomic_json(out/'ids.json',[r['read_id'] for r in rows])
    paths=[source/n for n in RETAIN]+[out/'ids.json']
    manifest=dict(files=[dict(path=str(p),size_bytes=p.stat().st_size,sha256=sha(p)) for p in paths])
    atomic_json(out/'manifest.json',manifest)
    bound=Bound(out/'manifest.json')
    sample=dict(library_id=conf['metadata']['library_id'],checkpoint=conf['metadata']['checkpoint'],
                bucket='c0' if conf['metadata']['is_control'] else 'c1',source=str(source),subset_ids=str(out/'ids.json'))
    selected,den,_,receipt=load_retained(bound,sample,200)
    demand(len(selected)==len(rows),'mini adapter selected wrong IDs')
    write_ledger(out/'selected_evidence.csv',selected)
    atomic_json(out/'RECEIPT.json',dict(**receipt,test='diagnostic mini view only; no OOF decisions or biological metrics',
                source_bytes_unchanged=all(sha(p)==e['sha256'] for p,e in zip(paths,manifest['files'])),post_host_denominator=den))
    return dict(reads=len(selected),library_id=sample['library_id'],post_host_denominator=den)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    p.add_argument('--retained-source')
    a=p.parse_args()
    out=new_output(a.output)
    demand(out.is_relative_to(PB/'smoke'),'smoke outputs must be beneath B41/smoke')
    limits(1)
    out.mkdir(parents=True)
    started=time.monotonic()
    sys.path.insert(0,str(ROOT/'tests'))
    from fixture_v4 import build
    config=build(out/'synthetic')
    # Actual public configured controller, including all three OOF bindings.
    command=[sys.executable,'-B',str(ROOT/'scripts/tdpcs_v4.py'),'--config',str(out/'synthetic/config.json')]
    run=subprocess.run(command,capture_output=True,text=True,timeout=120)
    (out/'controller.stdout.log').write_text(run.stdout)
    (out/'controller.stderr.log').write_text(run.stderr)
    demand(run.returncode==0,'synthetic reuse controller failed: '+run.stderr)
    from legacy_adapter import report_v4 as report
    from test_p3_adapter import fake_inputs
    report.configure(ROOT.parent,out/'synthetic_benchmark')
    (out/'synthetic_benchmark/results').mkdir(parents=True)
    inputs,lock=fake_inputs()
    lock['reporting']=dict(grid_contract=dict(row_key=['evaluation_universe','rule_id','classifier_arm','length_cutoff_bp','view','cutoff_fraction','recall_stratum','background_axis']))
    # Six artificial blocks; use the unchanged 10,000 paired-draw report algorithm.
    ends,named=report.analyze('primary_frozen_ge200',[200],inputs[6],inputs,lock)
    demand(named==2520 and len(ends)==15,'incomplete synthetic report')
    from legacy_adapter.benchmark_report_v4 import export
    export(out/'synthetic_benchmark',report.ARMS)
    mini=mini_retained(a.retained_source,out/'retained_mini') if a.retained_source else None
    atomic_json(out/'SMOKE_RESULT.json',dict(result='PASS',version='4.1',seconds=time.monotonic()-started,
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,synthetic_eligible_reads=64,
                synthetic_library_count=8,synthetic_named_grid_rows=named,synthetic_full_grid_tests=named//4,
                paired_draws=10000,real_retained_mini=mini,real_classifiers_started=0,model_fits=0,
                command=command,scope='synthetic OOF interface and report smoke; optional real retained read view only; no full-run evaluation'))
    print('PASS',out/'SMOKE_RESULT.json')


if __name__=='__main__':
    main()

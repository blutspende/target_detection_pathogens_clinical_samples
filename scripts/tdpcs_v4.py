#!/usr/bin/env python3
"""Revision-v4.1 configured controller: plan, reuse, inference, training, benchmark."""
import argparse
import copy
import csv
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
from guard_v4 import (ROOT, VERSION, NAME, demand, new_output, atomic_json, table,
                      Bound, limits, run_lock, sha, identity, now, unique, resource_settings, DEFAULT_RESOURCES)
from contracts_v4 import ARMS, CUTS, binary

TOP = {'control_rule', 'p4_lock', 'p4_lock_sha256', 'schema', 'version', 'mode', 'output', 'threads', 'arms', 'cutoff_bp', 'control_mode',
       'input_manifest', 'samples_file', 'policy', 'taxonomy', 'models', 'acquisition',
       'training', 'benchmark', 'report', 'retain', 'environment', 'resources'}
PATHS = ('p4_lock', 'input_manifest', 'samples_file', 'policy', 'taxonomy', 'output')


def path_at(value, base):
    p = Path(value).expanduser()
    return str((base/p if not p.is_absolute() else p).absolute())


def resolve_config(argv=None, environ=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', action='version', version=NAME)
    parser.add_argument('--config', required=True)
    parser.add_argument('--plan', '--validate-config', action='store_true', dest='plan')
    parser.add_argument('--output')
    parser.add_argument('--threads', type=int)
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ
    config_path = Path(args.config).resolve()
    conf = json.loads(config_path.read_text())
    demand(isinstance(conf, dict) and not set(conf)-TOP, 'unknown config keys: ' + str(set(conf)-TOP))
    demand(conf['schema'] == 'tdpcs-v4-config-1' and conf['version'] == VERSION, 'configuration schema/version mismatch')
    demand(conf['mode'] in ('reuse', 'infer', 'train', 'benchmark'), 'explicit mode required')
    demand(isinstance(conf.get('resources', {}), dict), 'resources must be an object')
    conf['resources'] = resource_settings(conf.get('resources'))
    demand(conf['mode'] != 'benchmark' or conf['resources'] == DEFAULT_RESOURCES,
           'frozen benchmark requires the default resource budgets')
    demand(conf['arms'] and len(set(conf['arms'])) == len(conf['arms']) and all(a in ARMS for a in conf['arms']), 'explicit unique arms required')
    demand(type(conf['cutoff_bp']) is int and conf['cutoff_bp'] in CUTS, 'cutoff must be explicit 100/150/200/300/500')
    demand(conf.setdefault('control_mode', 'annotate') in ('annotate', 'filter'), 'explicit NC4 decision mode required')
    conf.setdefault('control_rule', 'NC4_MIN3')
    demand(conf['control_rule'] in ('NC4_MIN3','P4_NESTED_NC'), 'unknown control rule')
    demand(conf['control_rule'] != 'P4_NESTED_NC' or conf['mode'] in ('reuse','benchmark'), 'P4 OOF lock is not an unseen-sample deployment model')
    demand(conf.get('retain') == 'all_evidence_scores_controls', 'full retention required')
    demand(conf.get('environment', {}) == {}, 'no implicit environment/tool overrides; use explicit configuration')
    for key in PATHS:
        if conf.get(key):
            conf[key] = path_at(conf[key], config_path.parent)
    override = args.output or env.get('TDPCS_V4_OUTPUT')
    if override:
        conf['output'] = path_at(override, Path.cwd())
    conf['threads'] = args.threads if args.threads is not None else int(env.get('TDPCS_V4_THREADS', conf['threads']))
    demand(type(conf['threads']) is int and 1 <= conf['threads'] <= 4, 'threads must be 1..4')
    sources = [conf[k] for k in ('input_manifest', 'samples_file', 'policy', 'taxonomy') if conf.get(k)]
    for p in sources:
        demand(Path(p).is_file(), 'missing explicit input: ' + p)
    conf['output'] = str(new_output(conf['output'], sources))
    # Config-relative paths are normalized explicitly, never guessed from the CWD.
    for arm, model in conf.get('models', {}).items():
        demand(arm in conf['arms'], 'model supplied for inactive arm')
        conf['models'][arm] = path_at(model, config_path.parent)
        demand(Path(conf['models'][arm]).is_file(), 'missing model binding')
    if conf['mode'] in ('reuse', 'infer'):
        demand(all(conf.get(k) for k in ('input_manifest', 'samples_file', 'policy', 'taxonomy')), 'input manifest, samples, scope and taxonomy required')
        demand(set(conf.get('models', {})) == set(conf['arms']), 'one explicit model binding per active arm required')
    if conf['mode'] == 'infer':
        validate_acquisition(conf.get('acquisition'), conf['arms'], config_path.parent)
    if conf['mode'] == 'train':
        demand(set(conf.get('training', {})) == set(conf['arms']), 'one training specification per arm required')
        for arm, train in conf['training'].items():
            demand(set(train) == {'features', 'truth', 'design', 'spec', 'Rscript'}, 'incomplete training files')
            for key, value in train.items():
                train[key] = path_at(value, config_path.parent)
                demand(Path(train[key]).is_file(), 'missing training input/tool')
            spec = json.loads(Path(train['spec']).read_text())
            demand(spec['arm'] == arm and spec['validation_unit'] == 'flowcell_blocked_donor', 'arm/LOFO training contract')
            demand(spec['length_cutoff_bp'] == conf['cutoff_bp'], 'training cutoff mismatch')
    if conf['mode'] == 'benchmark':
        demand(conf['cutoff_bp']==200 and set(conf['arms'])==set(ARMS), 'frozen full benchmark requires >=200 and all three arms; single-arm reuse is a separate mode')
        demand(set(conf.get('benchmark', {})) == {'project_root', 'science_lock', 'science_lock_sha256', 'manifest', 'p4_lock', 'p4_lock_sha256', 'p3_results', 'p4_results', 'k41_results'}, 'explicit frozen benchmark bindings required')
        for k in ('project_root', 'science_lock', 'manifest', 'p4_lock', 'p3_results', 'p4_results', 'k41_results'):
            conf['benchmark'][k] = path_at(conf['benchmark'][k], config_path.parent)
    conf['provenance'] = dict(version=VERSION, display_name=NAME, config_path=str(config_path), config_sha256=sha(config_path))
    return conf, args


def validate_acquisition(acq, arms, base):
    from compatibility import validate_options
    required = {'host_policy', 'host_reference', 'kraken_db', 'blast_db', 'taxonomy', 'taxid_resolution',
                'length_policy', 'min_length', 'length_floor', 'max_length', 'max_length_stage',
                'pre_host_min_length', 'min_mean_q', 'max_base_fraction', 'blast_policy', 'blast_rank',
                'blast_search', 'compatibility', 'tools'}
    demand(isinstance(acq, dict) and set(acq) == required, 'explicit acquisition contract required')
    demand(acq['host_policy'] in ('none', 'minimap2', 'minimap2_then_bwa'), 'host policy')
    demand(acq['length_policy'] in ('fixed', 'v2_dynamic', 'v3_dynamic'), 'length policy')
    for key in ('min_length', 'length_floor', 'max_length', 'pre_host_min_length'):
        demand(type(acq[key]) is int and acq[key] >= 0, 'invalid length')
    import math
    demand(type(acq['min_mean_q']) in (int, float) and math.isfinite(acq['min_mean_q']) and acq['min_mean_q'] >= 0, 'quality threshold')
    demand(type(acq['max_base_fraction']) in (int, float) and 0 < acq['max_base_fraction'] <= 1, 'composition threshold')
    demand(acq['max_length_stage'] in ('pre_host', 'post_host'), 'max length stage')
    expected_blast = 'disabled' if arms == ['kraken'] else 'all'
    demand(acq['blast_policy'] == expected_blast, 'independent BLAST must query every own eligible read')
    for key in ('host_reference', 'kraken_db', 'blast_db', 'taxonomy'):
        if acq[key]:
            acq[key] = path_at(acq[key], base)
    demand(acq['taxonomy'] and Path(acq['taxonomy']).is_file(), 'independent frozen taxonomy required in every arm')
    if acq['taxid_resolution'].get('deleted_file'):
        acq['taxid_resolution']['deleted_file'] = path_at(acq['taxid_resolution']['deleted_file'], base)
    needed = set()
    if acq['host_policy'] != 'none':
        needed.update(('minimap2', 'samtools'))
        demand(acq['host_reference'] and Path(acq['host_reference']).is_file(), 'missing host reference')
    if acq['host_policy'] == 'minimap2_then_bwa':
        needed.add('bwa')
        for ext in ('.amb', '.ann', '.bwt', '.pac', '.sa'):
            demand(Path(acq['host_reference']+ext).is_file(), 'missing host index ' + ext)
    if arms != ['blast']:
        needed.add('kraken2')
        for name in ('hash.k2d', 'opts.k2d', 'taxo.k2d'):
            demand(acq['kraken_db'] and (Path(acq['kraken_db'])/name).is_file(), 'missing Kraken component')
    if arms != ['kraken']:
        from compatibility import blast_components
        needed.add('blastn')
        demand(acq['blast_db'] and blast_components(acq['blast_db']), 'missing BLAST alias/volumes')
    if acq['length_policy'].endswith('dynamic'):
        needed.add('Rscript')
    demand(set(acq['tools']) == needed, 'tools must match active arm/host requirements')
    for key in needed:
        p = path_at(acq['tools'][key], base)
        demand(Path(p).is_file() and os.access(p, os.X_OK), 'missing executable: ' + key)
        acq['tools'][key] = p
    validate_options(acq, base)


def samples_from(bound, conf):
    samples = bound.rows(conf['samples_file'])
    indexed = unique(samples, lambda r: r['library_id'], 'sample')
    demand(samples, 'empty samples manifest')
    for row in samples:
        demand(all(row.get(k) for k in ('library_id', 'donor_id', 'flowcell_id', 'bucket', 'checkpoint', 'control_material')), 'incomplete sample design/provenance')
        key = 'source' if conf['mode'] == 'reuse' else 'input'
        demand(row.get(key), 'missing explicit sample ' + key)
        for field in ('source', 'short_source', 'retained_arm_root', 'subset_ids', 'input'):
            if row.get(field):
                row[field] = str((Path(conf['samples_file']).parent / row[field]).resolve())
        demand('/' not in row['library_id'] and row['library_id'] not in ('.', '..'), 'invalid library ID')
    from negctrl_v4 import validate_design
    validate_design(indexed)
    return samples, indexed


def acquire_sample(bound, sample, conf, out, policy):
    from acquisition_v4 import _prepare_reads
    from compatibility import build_contract, compare_contract, blast_argv
    from runtime_log import run_measured
    from kraken_selection import select_query
    from evidence import build_ledger, write_ledger
    acq = copy.deepcopy(conf['acquisition'])
    acq.update(arm=conf['arms'][0] if len(conf['arms']) == 1 else 'tdpcs', threads=conf['threads'],
               input=str(bound.path(sample['input'])),
               metadata=dict(library_id=sample['library_id'], checkpoint=sample['checkpoint'],
                             group_id=sample['flowcell_id'], file_id=sample['library_id'], is_control=sample['bucket']=='c0'))
    demand(acq['min_length'] == conf['cutoff_bp'] if acq['length_policy'] == 'fixed' else True, 'acquisition length/model cutoff mismatch')
    out.mkdir(parents=True, exist_ok=False)
    contract = build_contract(acq, ROOT)
    # Large-file size/mtime alone cannot authorize an acquisition profile.
    large = [r for r in contract['payload']['files'] if 'sha256' not in r.get('content', {})]
    if large:
        demand(acq['compatibility'].get('expected') and acq['compatibility'].get('large_file_revalidation'), 'large reference requires bound expected contract and content revalidation')
    atomic_json(out/'resolved_config.json', acq)
    atomic_json(out/'evidence_contract.json', contract)
    # Fail before any FASTQ/classifier work when deployment/model identity drifts.
    from contracts_v4 import feature_contract
    for arm in conf['arms']:
        binding=bound.js(conf['models'][arm])
        demand(binding['kind']=='deployment' and binding['fit_role']=='all_data_deployment','inference requires deployment binding')
        target=feature_contract(contract['id'],policy,sha(conf['taxonomy']),arm,conf['cutoff_bp'])
        demand(binding['feature_contract']==target['id'],'deployment feature contract mismatch before acquisition')
        base=Path(conf['models'][arm]).parent
        artifact=bound.path(base/binding['artifact'])
        runtime=bound.js(base/binding['runtime'])
        demand(runtime['status']=='validated' and runtime['model_sha256']==sha(artifact),'deployment runtime binding')
        run_measured([str((base/binding['Rscript']).resolve()),'--vanilla',ROOT/'R/check_model_contract.R',artifact,target['id']],out,'contract_preflight_'+arm)
    eligible = _prepare_reads(acq, out)
    demand(json.loads((out/'preprocessing.json').read_text())['cutoff'] == conf['cutoff_bp'], 'actual length cutoff requires its own compatible model')
    k, rep, blast = (out/n for n in ('kraken.tsv', 'kraken_report.tsv', 'blast.tsv'))
    if acq['arm'] != 'blast' and eligible.stat().st_size:
        run_measured([acq['tools']['kraken2'], '--db', acq['kraken_db'], '--threads', acq['threads'], '--output', k, '--report', rep, eligible], out, 'kraken2')
    else:
        k.write_text(''); rep.write_text('')
    query, ids = out/'blast_query.fa', out/'blast_query_ids.csv'
    select_query(eligible, k, rep, query, ids, acq['blast_policy'], acq['blast_rank'], acq['taxonomy'], acq['arm']!='blast', acq['taxid_resolution'])
    if acq['arm'] != 'kraken' and query.stat().st_size:
        run_measured(blast_argv(acq, query), out, 'blastn', blast)
    else:
        blast.write_text('')
    ledger = build_ledger(eligible, k, rep, blast, ids, acq['arm'], acq['taxonomy'], acq['taxid_resolution'])
    write_ledger(out/'evidence.csv', ledger)
    compare_contract(contract, build_contract(acq, ROOT), acq['compatibility'].get('large_file_revalidation'))
    atomic_json(out/'status.json', dict(status='evidence_complete', eligible_reads=len(ledger)))
    return out


def run_samples(conf, out):
    from import_v4_evidence import import_sample, load_scope
    from models_v4 import decide
    from negctrl_v4 import compare
    from runtime_log import measure_python
    bound = Bound(conf['input_manifest'], maximum_bytes=conf['resources']['input_bytes'])
    samples, libs = samples_from(bound, conf)
    policy, scope = load_scope(bound, conf['policy'], conf['taxonomy'])
    all_features, all_predictions, den, contracts = {}, {}, {}, {}
    choices = {}
    if conf.get('p4_lock'):
        from p4_v41 import validate_lock
        lockpath = Path(conf['p4_lock'])
        demand(sha(lockpath) == conf.get('p4_lock_sha256'), 'P4 lock hash mismatch')
        choices = validate_lock(json.loads(lockpath.read_text()))
    demand(conf['control_rule'] != 'P4_NESTED_NC' or choices, 'P4 filter requires explicit frozen lock')
    shared_profile = None
    for sample in samples:
        lib = sample['library_id']
        d = out/'libraries'/lib
        d.mkdir(parents=True, exist_ok=False)
        if conf['mode'] == 'infer':
            with measure_python(out, 'acquisition_' + lib):
                source = acquire_sample(bound, sample, conf, d/'acquisition', policy)
            sample = dict(sample, source=str(source))
            for previous in ('retained_arm_root','short_source','subset_ids'):
                sample.pop(previous,None)
            # Bind new acquisition artifacts before invoking the same import path.
            from import_v4_evidence import RETAIN
            for name in RETAIN:
                p = source/name
                bound.entries[str(p)] = dict(path=str(p), size_bytes=p.stat().st_size, sha256=sha(p))
        with measure_python(out, 'evidence_import_' + lib):
            imported = import_sample(bound, sample, conf['arms'], conf['cutoff_bp'], policy, scope, conf['taxonomy'], d)
        for arm, data in imported.items():
            if shared_profile is None:
                shared_profile = data['source_profile']
            demand(data['source_profile'] == shared_profile, 'sample/control preprocessing or search profile differs')
            if conf['mode'] == 'infer':
                demand(bound.js(conf['models'][arm])['kind'] == 'deployment', 'new inference requires deployment; no outer OOF substitution')
            predictions = decide(bound, conf['models'][arm], sample, arm, conf['cutoff_bp'], data, data['directory'])
            all_predictions[lib, arm] = predictions
            all_features.setdefault(arm, {})[lib] = {r['taxid']: r for r in data['features']}
            contracts[lib, arm] = data['contract']['id']
            den[lib] = data['denominator']
    summary, state = [], 'RESULTS_COMPLETE'
    for arm in conf['arms']:
        audits = []
        control_started = time.monotonic()
        features = all_features[arm]
        # Include every panel taxon even when no classifier produced a candidate.
        universe = set(policy.get('expected_taxids', [])) | {t for fs in features.values() for t in fs}
        for sample in samples:
            lib = sample['library_id']
            predictions = all_predictions[lib, arm]
            for tax in sorted(universe):
                prediction = predictions.get((lib, tax), dict(trusted='0', supported='false', predicted_prob='0', threshold='Inf'))
                row = compare(lib, tax, arm, conf['cutoff_bp'], libs, den, features, prediction,
                              mode='annotate', provenance=dict(feature_contract=contracts[lib, arm]))
                choice = choices.get((sample['flowcell_id'],arm))
                row.update(p4_status='not_evaluable', p4_reason='no_bound_outer_choice', p4_score=None, p4_call=None)
                if choice and row['status']=='evaluable':
                    from p4_v41 import predict
                    demand(conf['cutoff_bp']==200, 'P4 cutoff mismatch')
                    row.update(predict(choice, row, features[lib].get(tax), float(prediction['predicted_prob']), binary(prediction['supported'])))
                    row.update(p4_status='evaluable',p4_variant=choice['variant'],p4_threshold=choice['threshold'])
                row['selected_rule'] = conf['control_rule']
                row['decision_mode'] = conf['control_mode']
                if conf['control_mode']=='filter':
                    row['final_call'] = row['nc4_call'] if conf['control_rule']=='NC4_MIN3' else row['p4_call']
                else:
                    row['final_call'] = row['base_call']
                row['truth_nominal'] = int(sample['bucket'] != 'c0' and tax in policy.get('expected_taxids', []))
                row['bucket'] = sample['bucket']
                row['score_placeholder'] = (lib, tax) not in predictions
                audits.append(row)
        target = out/'arms'/arm
        table(target/'controls/NC4_MIN3/CALLS.tsv', audits)
        table(target/'controls/P4_NESTED_NC/CALLS.tsv', audits)
        table(target/'baseline/CALLS.tsv', [dict(library_id=r['library_id'], taxid=r['taxid'], base_call=r['base_call'],
                                               supported=r['supported'], model_score=r['model_score'], score_placeholder=r['score_placeholder']) for r in audits])
        if any(r['status'] != 'evaluable' or r['final_call'] is None for r in audits):
            state = 'NOT_EVALUABLE'
        from runtime_log import append
        append(out, dict(stage='controls_'+arm,wall_seconds=time.monotonic()-control_started,kind='python',threads=1,control_libraries=sum(s['bucket']=='c0' for s in samples),control_cost_policy='control acquisition measured once per library; no invented per-sample classifier cost'))
        summary.append(dict(arm=arm, rows=len(audits), not_evaluable=sum(r['status']!='evaluable' for r in audits),
                            baseline_calls=sum(r['base_call'] for r in audits),
                            nc4_calls=sum(r['nc4_call'] or 0 for r in audits), p4_calls=sum(r['p4_call'] or 0 for r in audits), p4_not_evaluable=sum(r['p4_status']!='evaluable' for r in audits), final_calls=sum(r['final_call'] or 0 for r in audits), production_veto_recommended=False))
    atomic_json(out/'ARM_SUMMARY.json', summary)
    atomic_json(out/'INPUT_GATES.json', dict(status='PASS', opened=sorted(bound.opened), verified_inputs=len(bound.verified)))
    write_summary(conf, out, summary, state)
    return state


def write_summary(conf, out, arms, status):
    labels={'tdpcs':'TDPCS','kraken':'Kraken2-Arm','blast':'BLASTn-Arm'}
    lines = [NAME, '', 'Status: ' + status, 'Kontrollmodus: ' + conf['control_mode'],
             'Gewählte optionale Regel: '+conf['control_rule'], '',
             'Standard: ungefilterte Sample-Taxon-Entscheidung mit verpflichtender Kontrollannotation.',
             'NC4_MIN3/P4_NESTED_NC besitzen keine allgemeine Produktionsfreigabe.',
             'P3: c5-Recall nach NC4 0 % in allen Armen; P4: NO_SUPERIOR_METHOD.',
             'Belege: revision/port/P3/P3_RESULTS.md und revision/port/P4/P4_STATUS.json.',
             'Fehlende Kontrolle: nicht auswertbar. Fehlender P4-Vertrag: P4 nicht auswertbar.', '',
             'Arm | Basiscalls | NC4-Calls | P4-Calls | P4 nicht auswertbar | Finale Calls',
             '--- | ---: | ---: | ---: | ---: | ---:']
    lines += [f"{labels[r['arm']]} | {r['baseline_calls']} | {r['nc4_calls']} | {r['p4_calls']} | {r['p4_not_evaluable']} | {r['final_calls']}" for r in arms]
    lines += ['', 'Dieser Probenbericht schätzt keine Benchmarkgüte. Der explizite Benchmarkmodus berichtet',
              'FN und FP getrennt mit gepaarten Sechs-Flowcell-CIs, c4/c5 separat, gegen EPI2ME-common und -native.',
              'Zielkonflikt: weniger FN gegenüber Common kann mehr FP begleiten; Native kann mehr Hintergrund und höheren Recall haben.',
              'Die beobachteten Richtungen werden im TRADEOFF_REPORT geprüft; keine Überlegenheit bei gematchtem Hintergrund.',
              'Große Referenzbyteidentität und native Workflow-/Containerkette: nicht neu vollständig geprüft (UNKLAR).']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')


def run_training(conf, out):
    from runtime_log import run_measured
    for arm, train in conf['training'].items():
        d = out/'arms'/arm
        d.mkdir(parents=True, exist_ok=False)
        before = {k: sha(train[k]) for k in ('features', 'truth', 'design', 'spec')}
        run_measured([train['Rscript'], '--vanilla', ROOT/'R/train_glmm.R',
                      *[train[k] for k in ('features', 'truth', 'design', 'spec')],
                      d/'deployment.rds', d/'outer_predictions.csv', d/'metrics.json'], d, 'nested_training')
        demand(before == {k: sha(train[k]) for k in before}, 'training inputs changed')
        atomic_json(d/'TRAINING_RECEIPT.json', dict(version=VERSION, sources=before,
                    role='development_only; OOF evaluation distinct from all-data deployment; no control-qualified inference released'))
    return 'TRAINING_ARTIFACTS_ONLY'


def run_benchmark(conf, out):
    from reuse_regression_v41 import run
    return run(conf, out)


def main(argv=None):
    try:
        conf, args = resolve_config(argv)
        if args.plan:
            print(json.dumps(dict(status='VALID_PLAN', config=conf, no_tools_started=True, no_outputs_created=True), indent=2))
            return 0
        effective_resources = limits(conf['threads'], conf['resources'])
        out = Path(conf['output'])
        out.mkdir(parents=True, exist_ok=False)
        started = time.monotonic()
        with run_lock(out):
            atomic_json(out/'resolved_config.json', conf)
            atomic_json(out/'RESOURCE_LIMITS.json', effective_resources)
            atomic_json(out/'STATUS.json', dict(status='RUNNING', version=VERSION, started_at=now()))
            try:
                status = run_training(conf, out) if conf['mode']=='train' else run_benchmark(conf, out) if conf['mode']=='benchmark' else run_samples(conf, out)
                atomic_json(out/'STATUS.json', dict(status=status, version=VERSION, mode=conf['mode'],
                            seconds=time.monotonic()-started, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            except BaseException as exc:
                atomic_json(out/'STATUS.json', dict(status='STOP_REQUIRED', version=VERSION, reason=str(exc)))
                raise
        print(status)
        return 0 if status != 'NOT_EVALUABLE' else 2
    except Exception as exc:
        print(NAME + ' ERROR: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

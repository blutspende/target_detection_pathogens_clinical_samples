#!/usr/bin/env python3
"""Run an offline synthetic demo through the public controller and check its outputs."""
import argparse
import csv
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

from guard_v4 import ROOT, atomic_json, demand, limits, new_output, sha


def real_acquisition(root, out):
    """Build tiny artificial references with installed real classifiers; no downloads."""
    from acquisition_fixture_v4 import make
    from fixture_v4 import js, refresh
    from compatibility import build_contract
    from contracts_v4 import feature_contract
    from runtime_log import run_measured

    names = ('minimap2', 'bwa', 'samtools', 'kraken2', 'kraken2-build', 'blastn', 'makeblastdb', 'Rscript')
    tools = {name: shutil.which(name) for name in names}
    demand(all(tools.values()), 'missing demo tools: ' + ', '.join(n for n, p in tools.items() if not p))
    config = make(root)
    refs = root / 'real_references'
    refs.mkdir()
    setup = out / 'reference_setup'
    setup.mkdir()
    rng = random.Random(941)
    sequences = {name: ''.join(rng.choices('ACGT', k=10000)) for name in ('host', 'alpha', 'beta')}
    host = refs / 'host.fa'
    host.write_text('>synthetic_host\n' + sequences['host'] + '\n')
    run_measured([tools['bwa'], 'index', host], setup, 'build_host')
    kraken = refs / 'kraken'
    taxonomy = kraken / 'taxonomy'
    taxonomy.mkdir(parents=True)
    taxa = [(1, 1, 'no rank', 'root'), (2, 1, 'superkingdom', 'Bacteria'),
            (20, 2, 'species', 'Synthetic alpha'), (30, 2, 'species', 'Synthetic beta')]
    (taxonomy / 'nodes.dmp').write_text(''.join(
        f'{tax}\t|\t{parent}\t|\t{rank}\t|\t\t|\t0\t|\t0\t|\t11\t|\t1\t|\t0\t|\t1\t|\t0\t|\t0\t|\t\t|\n'
        for tax, parent, rank, _ in taxa))
    (taxonomy / 'names.dmp').write_text(''.join(
        f'{tax}\t|\t{name}\t|\t\t|\tscientific name\t|\n' for tax, _, _, name in taxa))
    library = refs / 'kraken_library.fa'
    library.write_text(''.join(f'>kraken:taxid|{tax}|{name}\n{sequences[name]}\n'
                               for tax, name in ((20, 'alpha'), (30, 'beta'))))
    run_measured([tools['kraken2-build'], '--add-to-library', library, '--db', kraken], setup, 'add_kraken_library')
    run_measured([tools['kraken2-build'], '--build', '--db', kraken, '--threads', '1'], setup, 'build_kraken')
    blast = refs / 'blast'
    fasta = refs / 'blast_library.fa'
    fasta.write_text(''.join(f'>{name}\n{sequences[name]}\n' for name in ('alpha', 'beta')))
    taxids = refs / 'blast_taxids.tsv'
    taxids.write_text('alpha\t20\nbeta\t30\n')
    run_measured([tools['makeblastdb'], '-in', fasta, '-dbtype', 'nucl', '-parse_seqids',
                  '-taxid_map', taxids, '-out', blast], setup, 'build_blast')
    acquisition = config['acquisition']
    acquisition.update(host_reference=str(host), kraken_db=str(kraken), blast_db=str(blast),
                       tools={n: tools[n] for n in ('minimap2', 'bwa', 'samtools', 'kraken2', 'blastn')})
    contract = build_contract(dict(acquisition, arm='tdpcs', threads=1), ROOT)
    policy = json.loads(Path(config['policy']).read_text())
    for arm in config['arms']:
        target = feature_contract(contract['id'], policy, sha(config['taxonomy']), arm, config['cutoff_bp'])
        artifact = root / (arm + '_real_demo.rds')
        run_measured([tools['Rscript'], '--vanilla', ROOT / 'tests/create_synthetic_model.R',
                      target['id'], artifact, arm], setup, 'make_demo_model_' + arm, cwd=ROOT)
        runtime = root / (arm + '_real_runtime.json')
        js(runtime, dict(status='validated', model_sha256=sha(artifact), scope='synthetic wiring model only'))
        binding = dict(schema='tdpcs-port-model-binding-1', kind='deployment', arm=arm,
                       cutoff_bp=config['cutoff_bp'], feature_contract=target['id'],
                       fit_role='all_data_deployment', artifact=str(artifact), runtime=str(runtime), Rscript=tools['Rscript'])
        js(Path(config['models'][arm]), binding)
    with Path(config['samples_file']).open() as stream:
        samples = list(csv.DictReader(stream, delimiter='\t'))
    for sample in samples:
        reads = [(f'beta{i}', sequences['beta'][i*500:i*500+200], 'I') for i in range(2)]
        if sample['bucket'] != 'c0':
            reads += [(f'alpha{i}', sequences['alpha'][i*500:i*500+200], 'I') for i in range(4)]
        reads += [(f'host{i}', sequences['host'][i*500:i*500+200], 'I') for i in range(2)]
        reads += [('short', sequences['alpha'][3000:3150], 'I'),
                  ('bad_quality', sequences['alpha'][3500:3700], '!'), ('composition', 'A'*200, 'I')]
        Path(sample['input']).write_text(''.join(f'@{name}\n{seq}\n+\n{q*len(seq)}\n' for name, seq, q in reads))
    js(root / 'config.json', config)
    refresh(root)
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='new directory inside this checkout\'s runs/')
    parser.add_argument('--mode', choices=('reuse', 'synthetic-infer', 'real-tools'), default='reuse')
    args = parser.parse_args()
    out = new_output(args.output)
    demand(out.is_relative_to(ROOT / 'runs'), 'demo output must be under this checkout\'s runs/')
    limits(1)
    out.mkdir(parents=True)
    (ROOT / 'tests/.tmp').mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / 'tests'))
    from fixture_v4 import build
    if args.mode == 'reuse':
        config = build(out / 'inputs')
    elif args.mode == 'synthetic-infer':
        from acquisition_fixture_v4 import make
        config = make(out / 'inputs')
    else:
        config = real_acquisition(out / 'inputs', out)
    command = [sys.executable, '-B', ROOT / 'scripts/tdpcs_v4.py', '--config', out / 'inputs/config.json']
    run = subprocess.run(command, capture_output=True, text=True, timeout=300)
    (out / 'controller.stdout.log').write_text(run.stdout)
    (out / 'controller.stderr.log').write_text(run.stderr)
    demand(run.returncode == 0, 'demo controller failed: ' + run.stderr)
    result = Path(config['output'])
    status = json.loads((result / 'STATUS.json').read_text())['status']
    demand(status == 'RESULTS_COMPLETE', 'unexpected demo status: ' + status)
    libraries = sorted((result / 'libraries').iterdir())
    demand(len(libraries) == 8, 'expected eight artificial libraries')
    summary = json.loads((result / 'ARM_SUMMARY.json').read_text())
    demand({a['arm'] for a in summary} == {'kraken', 'blast', 'tdpcs'}, 'expected all three arms')
    for arm in summary:
        demand(arm['not_evaluable'] == 0 and arm['final_calls'] == arm['baseline_calls'],
               'annotation must preserve evaluable baseline calls')
    if args.mode == 'reuse':
        demand({a['arm']: a['baseline_calls'] for a in summary} == {'kraken': 4, 'blast': 8, 'tdpcs': 8},
               'synthetic reuse calls differ from the documented expected output')
    if args.mode == 'real-tools':
        for library in libraries:
            prep = json.loads((library / 'acquisition/preprocessing.json').read_text())
            expected = (7, 5, 3) if library.name.endswith('_c0') else (11, 9, 7)
            observed = tuple(prep[k] for k in ('input_reads', 'pre_host_reads', 'post_host_reads'))
            demand(observed == expected, 'real-tool QC/host counts differ from the artificial input design')
            with (library / 'blast/features.csv').open() as stream:
                counts = {r['taxid']: int(r['union_count']) for r in csv.DictReader(stream)}
            demand(counts == ({'30': 2} if library.name.endswith('_c0') else {'20': 4, '30': 2}),
                   'real BLAST did not recover the designed exact-match reads')
            with (library / 'kraken/features.csv').open() as stream:
                kraken_counts = {r['taxid']: int(r['union_count']) for r in csv.DictReader(stream)}
            demand(kraken_counts == counts, 'real Kraken did not recover the designed exact-match reads')
    receipt = dict(status='PASS', mode=args.mode, libraries=8, arms=summary,
                   real_classifiers=args.mode == 'real-tools',
                   scope='Artificial reads/references and synthetic model only; no biological or clinical performance estimate.')
    atomic_json(out / 'DEMO_RESULT.json', receipt)
    print('PASS:', out / 'DEMO_RESULT.json')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print('Demo failed: ' + str(exc), file=sys.stderr)
        sys.exit(1)

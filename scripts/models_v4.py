"""Arm-specific deployment or frozen OOF binding; no implicit training/refit."""
import math
from pathlib import Path
from legacy_adapter import arm as canonical_arm
from contracts_v4 import check_predictions, check_contract
from guard_v4 import demand, unique, sha, atomic_json, ROOT, table
from runtime_log import run_measured

NUMERIC = ('count_1', 'count_2', 'combined_count', 'union_count', 'concordant_count',
           'richness_count', 'eligible_reads', 'denominator', 'abundance_fraction', 'abundance_percent',
           'log1p_kraken_per_million', 'log1p_blast_per_million', 'concordant_fraction')


def decide(bound, binding_path, sample, arm, cutoff, imported, run_dir):
    binding = bound.js(binding_path)
    base = Path(binding_path).parent
    def at(path):
        return str((base / path).resolve())
    for key in ('predictions', 'fold_manifest', 'artifact', 'runtime', 'Rscript'):
        if binding.get(key):
            binding[key] = at(binding[key])
    for key in ('source_contracts', 'feature_tables'):
        if key in binding:
            binding[key] = {lib: at(path) for lib, path in binding[key].items()}
    demand(binding['schema'] == 'tdpcs-port-model-binding-1' and binding['arm'] == arm and
           binding['cutoff_bp'] == cutoff, 'model binding arm/cutoff mismatch')
    target = imported['contract']
    if binding['kind'] == 'outer_oof':
        demand(not sample.get('subset_ids'), 'diagnostic subset cannot reuse full-library OOF decisions')
        lib = sample['library_id']
        source = bound.js(binding['source_contracts'][lib])
        check_contract(source)
        demand(source['id'] in binding['accepted_feature_contracts'], 'unaccepted historical feature contract')
        payload = source['payload']
        demand(canonical_arm(payload['arm']) == arm and payload['scope'] == target['payload']['scope']['id'] and
               payload['taxonomy_sha256'] == target['payload']['taxonomy_sha256'], 'source/target scope, taxonomy or arm drift')
        demand(payload['source_search_contract'] == target['payload']['source_search_contract'], 'source search contract drift')
        reference = bound.rows(binding['feature_tables'][lib])
        reference = [r for r in reference if r['library_id'] == lib]
        a = unique(reference, lambda r: r['taxid'], 'OOF source feature')
        b = {r['taxid']: r for r in imported['features']}
        demand(a.keys() == b.keys(), 'OOF candidate identity changed; explicit refit/regeneration required')
        for tax, row in a.items():
            demand(row['evidence_contract'] == source['id'], 'historical source contract mismatch')
            for f in NUMERIC:
                demand(float(row[f]) == float(b[tax][f]), 'OOF numeric feature drift: ' + f)
        folds = bound.js(binding['fold_manifest'])
        fold = folds[sample['flowcell_id']]
        demand(fold['outer_test'] == sample['flowcell_id'] and sample['flowcell_id'] not in fold['outer_train'], 'outer evaluation leakage')
        demand(sample['donor_id'] not in fold['training_donors'], 'outer donor leakage')
        demand(len(fold['inner_splits']) == len(fold['outer_train']) and len(set(fold['outer_train'])) == len(fold['outer_train']), 'incomplete inner folds')
        demand({s['test'] for s in fold['inner_splits']} == set(fold['outer_train']), 'missing/duplicate inner test fold')
        for split in fold['inner_splits']:
            demand(set(split['train']) == set(fold['outer_train']) - {split['test']}, 'inner training leakage/missing group')
        demand(fold['threshold_source'] == 'inner_oof_only', 'OOF threshold provenance')
        predictions = [r for r in bound.rows(binding['predictions']) if r['library_id'] == lib]
        predictions = [dict(r, arm=canonical_arm(r['arm'])) for r in predictions]
        checked = check_predictions(imported['features'], predictions, arm, sample['flowcell_id'])
        migration = dict(source_contract=source, target_contract=target, equality='all numeric features and candidate keys identical',
                         source_predictions_sha256=sha(binding['predictions']), original_contract_preserved=True)
    elif binding['kind'] == 'deployment':
        demand(binding['feature_contract'] == target['id'], 'deployment feature contract mismatch; no automatic migration/refit')
        demand(binding['fit_role'] == 'all_data_deployment', 'OOF package cannot substitute for deployment')
        artifact = bound.path(binding['artifact'])
        runtime = bound.js(binding['runtime'])
        demand(runtime['status'] == 'validated' and runtime['model_sha256'] == sha(artifact), 'deployment/runtime artifact binding')
        output = Path(run_dir) / 'predictions.csv'
        run_measured([binding['Rscript'], '--vanilla', ROOT/'R/run_glmm.R', imported['directory']/'features.csv', artifact, output],
                     run_dir, 'model_inference')
        import csv
        with output.open() as f:
            predictions = list(csv.DictReader(f))
        checked = check_predictions(imported['features'], predictions, arm)
        migration = dict(feature_contract=target['id'], model_sha256=sha(artifact), fit_role='all_data_deployment')
    else:
        raise ValueError('unsupported model kind; no fallback')
    atomic_json(Path(run_dir)/'MODEL_RECEIPT.json', migration)
    # Persist unthresholded scores, failed operating targets, and unsupported rows.
    if binding['kind'] == 'outer_oof':
        table(Path(run_dir)/'predictions.csv', predictions, delimiter=',')
    return checked

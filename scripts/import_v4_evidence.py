"""Read-only s07k_v4/retained-ledger adapter; no classifiers or model fitting.

Historical source contracts remain unchanged. Port contracts and equality receipts
are new artifacts. Optional short strata are combined by disjoint IDs, not calls.
"""
import csv
import json
from pathlib import Path
from evidence import read_ledger, validate_ledger, write_ledger
from analysis_projection import project, Scope
from sample_taxon_features import build_features, write_features
from legacy_adapter import arm as canonical_arm, historical_arm
from contracts_v4 import feature_contract, check_contract
from guard_v4 import demand, unique, sha, identity, atomic_json, table

RETAIN = ('evidence.csv', 'read_manifest.csv', 'preprocessing.json', 'status.json',
          'resolved_config.json', 'evidence_contract.json', 'kraken.tsv', 'kraken_report.tsv',
          'blast.tsv', 'blast_query_ids.csv')


def load_scope(bound, policy_path, taxonomy_path):
    policy = bound.js(policy_path)
    unsigned = dict(policy)
    unsigned.pop('id', None)
    demand(policy['id'] == identity(unsigned), 'scope policy identity mismatch')
    nodes = bound.rows(taxonomy_path)
    unique(nodes, lambda r: r['taxid'], 'taxonomy')
    parents = {r['taxid']: r['parent_taxid'] for r in nodes if not r.get('merged_into')}
    merged = {r['taxid']: r['merged_into'] for r in nodes if r.get('merged_into')}
    return policy, Scope(policy, parents, merged)


def load_retained(bound, sample, cutoff):
    source = Path(sample['source'])
    for name in RETAIN:
        bound.path(source / name)
    conf = bound.js(source / 'resolved_config.json')
    meta = conf['metadata']
    demand(meta['library_id'] == sample['library_id'] and meta['checkpoint'] == sample['checkpoint'], 'source sample identity')
    demand(meta['is_control'] == (sample['bucket'] == 'c0'), 'source control role')
    status = bound.js(source / 'status.json')
    demand(status['status'] in ('evidence_complete', 'prediction_complete'), 'incomplete retained source')
    contract = bound.js(source / 'evidence_contract.json')
    check_contract(contract)
    manifest = unique(bound.rows(source / 'read_manifest.csv'), lambda r: r['read_id'], 'post-host read')
    demand(all(r['eligible'] in ('0', '1') and int(r['read_length']) > 0 for r in manifest.values()), 'invalid read manifest')
    prep = bound.js(source / 'preprocessing.json')
    denominator = len(manifest)
    demand(denominator > 0 and prep['post_host_reads'] == prep['abundance_denominator'] == denominator,
           'post-host denominator mismatch')
    rows = read_ledger(bound.path(source / 'evidence.csv'))
    demand({r['read_id'] for r in rows} == {k for k, r in manifest.items() if r['eligible'] == '1'}, 'eligible/source ledger IDs differ')
    strata = sample.get('short_source')
    if strata:
        short = Path(strata)
        receipt = bound.js(short / 'EXTRACTION.json')
        settings = bound.js(short / 'SEARCH_SETTINGS.json')
        demand(settings['frozen_config_sha256'] == sha(source / 'resolved_config.json') and not settings['new_host_pass'], 'short search source drift')
        for key in ('blast_search', 'blast_db', 'kraken_db'):
            demand(settings[key] == conf[key], 'short stratum search mismatch')
        extra = read_ledger(bound.path(short / 'evidence.csv'))
        demand(receipt['denominator'] == denominator and receipt['overlap'] == 0, 'short stratum exposure/overlap')
        demand({r['read_id'] for r in extra} == {k for k, r in manifest.items() if 100 <= int(r['read_length']) < 200}, 'short stratum IDs')
        rows += extra
        validate_ledger(rows)
    selected = {k for k, r in manifest.items() if int(r['read_length']) >= cutoff}
    # Optional miniature diagnostic import; never use full-library OOF scores on it.
    if sample.get('subset_ids'):
        ids = bound.js(sample['subset_ids'])
        demand(isinstance(ids, list) and len(ids) == len(set(ids)) and set(ids) <= selected, 'invalid diagnostic subset IDs')
        selected = set(ids)
    indexed = unique(rows, lambda r: r['read_id'], 'source strata')
    demand(selected <= indexed.keys(), 'cutoff needs unavailable raw evidence; no reclassification fallback')
    for rid, row in indexed.items():
        demand(rid in manifest and row['read_length'] == int(manifest[rid]['read_length']), 'source length mismatch')
    rows = [r for r in rows if r['read_id'] in selected]
    receipt = dict(source=str(source), source_contract=contract, source_sha256={n: sha(source/n) for n in RETAIN},
                   selected_ids_sha256=identity(sorted(selected)), selected_reads=len(rows), denominator=denominator,
                   cutoff_bp=cutoff, subset_diagnostic=bool(sample.get('subset_ids')),
                   migration='new port contract; source contract preserved; features recomputed from identical selected raw rows',
                   classification_started=False, model_fit_started=False)
    return rows, denominator, conf, receipt


def import_sample(bound, sample, arms, cutoff, policy, scope, taxonomy_path, out):
    rows, denominator, conf, receipt = load_retained(bound, sample, cutoff)
    source_arm = canonical_arm(conf['arm'])
    demand(source_arm == 'tdpcs' or arms == [source_arm], 'source lacks requested classifier evidence')
    source_profile = {k: conf.get(k) for k in ('pre_host_min_length', 'min_mean_q', 'max_base_fraction', 'host_policy', 'host_reference', 'kraken_db', 'blast_db', 'taxonomy', 'taxid_resolution', 'blast_policy', 'blast_search', 'length_policy', 'min_length', 'length_floor', 'max_length', 'max_length_stage')}
    result = {}
    for arm in arms:
        d = Path(out) / arm
        d.mkdir(parents=True, exist_ok=False)
        c = feature_contract(receipt['source_contract']['id'], policy, sha(taxonomy_path), arm, cutoff)
        ledger = project(rows, arm, scope)
        features = build_features(ledger, conf['metadata'], arm, denominator, c['id'])
        write_ledger(d / 'evidence.csv', ledger)
        write_features(d / 'features.csv', features)
        atomic_json(d / 'feature_contract.json', c)
        # Where present, prove exact numeric equality to original fixed200 features.
        old = sample.get('retained_arm_root')
        equality = None
        if old and cutoff == 200 and not sample.get('subset_ids'):
            original_path = Path(old) / arm / 'features.csv'
            if not original_path.is_file():
                original_path = Path(old) / historical_arm(arm) / 'features.csv'
            original = bound.rows(original_path)
            fields = ('taxid', 'count_1', 'count_2', 'union_count', 'concordant_count', 'denominator',
                      'log1p_kraken_per_million', 'log1p_blast_per_million', 'concordant_fraction')
            a = unique(original, lambda r: r['taxid'], 'historical feature')
            b = {r['taxid']: r for r in features}
            demand(a.keys() == b.keys(), 'feature migration taxon keys differ')
            for tax in a:
                for f in fields[1:]:
                    demand(float(a[tax][f]) == float(b[tax][f]), 'feature migration changed ' + f)
            equality = dict(status='PASS', fields=list(fields), source_sha256=sha(bound.path(original_path)))
        atomic_json(d / 'MIGRATION_RECEIPT.json', dict(**receipt, target_contract=c['id'], arm=arm,
                                                     exact_numeric_equality=equality, source_profile=source_profile))
        result[arm] = dict(features=features, contract=c, directory=d, denominator=denominator, source_profile=source_profile)
    return result

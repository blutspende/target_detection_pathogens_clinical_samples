"""Explicit v4 sample, arm, scope, length and source/target contracts."""
import math
from guard_v4 import demand, identity, VERSION, ROOT, sha

ARMS = ('kraken', 'blast', 'tdpcs')
CUTS = (100, 150, 200, 300, 500)


def validate_metadata(metadata):
    demand(set(metadata) == {'library_id', 'checkpoint', 'group_id', 'file_id', 'is_control'}, 'explicit metadata fields required')
    for key in ('library_id', 'checkpoint'):
        demand(isinstance(metadata[key], str) and metadata[key].strip(), 'missing ' + key)
    for key in ('group_id', 'file_id'):
        demand(metadata[key] is None or isinstance(metadata[key], str) and metadata[key].strip(), 'invalid ' + key)
    demand(type(metadata['is_control']) is bool, 'explicit is_control boolean required')


def feature_contract(source_id, policy, taxonomy_sha, arm, cutoff):
    demand(arm in ARMS and cutoff in CUTS, 'arm/cutoff mismatch')
    modules = ('evidence.py', 'kraken_selection.py', 'sample_taxon_features.py', 'analysis_projection.py', 'contracts_v4.py')
    payload = dict(schema='tdpcs-port-feature-1', release=VERSION, source_search_contract=source_id,
                   arm=arm, cutoff_bp=cutoff, scope=policy, taxonomy_sha256=taxonomy_sha,
                   denominator='all_post_host_before_length_and_scope', feature_schema='tdpcs-features-1',
                   producer_sha256={n: sha(ROOT / 'scripts' / n) for n in modules})
    return dict(id=identity(payload), payload=payload)


def check_contract(contract):
    demand(contract.get('id') == identity(contract.get('payload')), 'contract payload hash mismatch')


def binary(value):
    demand(str(value).lower() in ('true', 'false', '1', '0'), 'invalid boolean/call')
    return str(value).lower() in ('true', '1')


def check_predictions(features, predictions, arm, fold=None):
    from guard_v4 import unique
    f = unique(features, lambda r: (r['library_id'], r['taxid']), 'feature')
    p = unique(predictions, lambda r: (r['library_id'], r['taxid']), 'prediction')
    demand(set(f) <= set(p), 'existing candidate missing model prediction')
    for key, row in p.items():
        demand(row['arm'] == arm and row['unit'] == 'sample_taxon', 'prediction arm/unit mismatch')
        score = float(row['predicted_prob'])
        demand(math.isfinite(score) and 0 <= score <= 1, 'invalid model score')
        support = binary(row['supported'])
        call = binary(row['trusted'])
        threshold = float(row['threshold'])
        demand(not math.isnan(threshold) and threshold >= 0, 'invalid threshold')
        demand(call == (support and score >= threshold), 'score/threshold/call mismatch')
        demand(support == (key in f), 'candidate support mismatch')
        if fold is not None:
            demand(row.get('fold') == fold == row.get('group_id'), 'OOF held-out fold mismatch')
    return p

"""PORT-P3 read-only input gates. Writes reports exclusively beneath P3.

No FASTQ access, project imports, model fitting, calls, gates or performance
calculation. Every external data file opened is in the frozen P2 manifest.
"""
import csv
import hashlib
import json
import resource
import signal
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = P2 = P3 = LOCK_PATH = MANIFEST_PATH = None

def configure(project, output, lock_path, manifest_path):
    global ROOT, P3, LOCK_PATH, MANIFEST_PATH
    ROOT, P3 = Path(project).resolve(), Path(output).resolve()
    LOCK_PATH, MANIFEST_PATH = Path(lock_path).resolve(), Path(manifest_path).resolve()

ARMS = ('kraken', 'blast', 'dual')


def now():
    return datetime.now(timezone.utc).isoformat()


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


from guard_v4 import atomic_json as save


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (15_000_000_000, 15_000_000_000))
    signal.alarm(1740)  # each invocation strictly below 30 minutes


from guard_v4 import Bound as GuardedBound

class Bound(GuardedBound):
    def __init__(self):
        super().__init__(MANIFEST_PATH)


def unique(rows, key, label):
    data = {}
    for r in rows:
        k = key(r)
        demand(k not in data, 'duplicate ' + label + ': ' + str(k))
        data[k] = r
    return data


def read_ledger(bound, path, selected, lengths):
    rows = bound.rows(path)
    data = unique(rows, lambda r: r['read_id'], str(path))
    demand(set(data) == selected, 'read ID selection mismatch: ' + str(path))
    for rid, row in data.items():
        demand(int(row['read_length']) == lengths[rid], 'read length mismatch ' + rid)
    return data


def run():
    started = time.monotonic()
    b = Bound()
    lock = json.loads(LOCK_PATH.read_text())
    report = dict(started_at=now(), status='CHECKING', mismatches=[], files=[])
    for i, e in enumerate(b.manifest['files']):
        p = Path(e['path'])
        size = p.stat().st_size
        digest = sha(p)
        ok = size == e['size_bytes'] and digest == e['sha256']
        report['files'].append(dict(path=str(p), size_bytes=size, sha256=digest, passed=ok))
        if not ok:
            report['mismatches'].append(str(p))
        if (i + 1) % 250 == 0:
            print('input hashes', i + 1, flush=True)
    report.update(status='FAIL' if report['mismatches'] else 'PASS', finished_at=now())
    save(P3 / 'results/INPUT_HASH_GATES.json', report)
    demand(not report['mismatches'], 'hash/size mismatch: ' + str(report['mismatches']))
    design = b.rows(ROOT / 'revision/decisions/WP4_S07M/DESIGN_v6.csv')
    libs = unique(design, lambda r: r['library_id'], 'design')
    den = unique(b.rows(ROOT / 'revision/wp5/controls_s09/LIBRARY_DENOMINATORS.tsv'), lambda r: r['library_id'], 'denominators')
    demand(set(libs) == set(den) == set(lock['populations']['libraries']), 'library identity')
    demand(len({r['donor_id'] for r in design}) == 8 and len({r['flowcell_id'] for r in design}) == 6, 'blocks')
    controls = [r for r in design if r['is_control'] == 'true']
    for lib, r in libs.items():
        demand({x['flowcell_id'] for x in design if x['donor_id'] == r['donor_id']} == {r['flowcell_id']}, 'donor spans folds')
        for k in ('donor_id', 'flowcell_id', 'bucket'):
            demand(r[k] == den[lib][k], 'S09 metadata ' + lib + k)
        demand((r['bucket'] == 'c0') == (r['is_control'] == 'true'), 'control role')
        if r['bucket'] != 'c0':
            cs = [c['library_id'] for c in controls if c['donor_id'] == r['donor_id'] and c['flowcell_id'] == r['flowcell_id']]
            demand(cs == [lock['controls']['positive_pairs'][lib]] == [den[lib]['paired_control']], 'positive control pair')
        else:
            cs = sorted(c['library_id'] for c in controls if c['flowcell_id'] != r['flowcell_id'])
            demand(cs == sorted(lock['controls']['c0_control_sets'][lib]), 'c0 block exclusion')
    # Verify every hash link whose target is part of the bound input catalogue.
    receipt_links = []
    for name in b.entries:
        if name.endswith('/TABLE_RECEIPT.json'):
            receipt = b.js(name)
            checked = []
            for rel, digest in receipt['files'].items():
                target = str(Path(name).parent / rel)
                if target in b.entries:
                    demand(b.entries[target]['sha256'] == digest, 'table receipt link ' + target)
                    checked.append(target)
            receipt_links.append(dict(path=name, bound_targets_checked=checked,
                                      unbound_historical_targets_not_required=len(receipt['files']) - len(checked)))
    short_root = ROOT / 'revision/wp8/short_100_199_s15'
    merge = ROOT / 'revision/wp8/merge_s15'
    plan = b.js(ROOT / 'revision/decisions/WP8_S15/SHORT_STRATUM_PLAN_v22.json')
    rule = b.js(ROOT / 'revision/decisions/WP8_S15/MERGE_RULE_LOCK_v2.json')
    demand(identity(plan['payload']) == plan['id'], 'S15 plan identity')
    demand(hashlib.sha256(rule['rule'].encode()).hexdigest() == rule['sha256'], 'merge rule identity')
    for root in (short_root, merge / 'cutoff_100', merge / 'cutoff_150'):
        rr = b.js(root / 'RUN_RESULT.json')
        demand(rr['exit_code'] == 0 and rr['inputs_unchanged'] and rr['plan'] == plan['id'], 'S15 completion ' + str(root))
    aggregations = {}
    for cut in (100, 150):
        root = merge / ('cutoff_' + str(cut))
        before, after = (b.js(root / ('INPUT_GATE_' + which + '.json')) for which in ('BEFORE', 'AFTER'))
        demand(before == after and before['status'] == 'PASS', 'S15 before/after gate')
        aggregations[cut] = unique(b.js(root / 'AGGREGATION.json')['libraries'], lambda r: r['library_id'], 'aggregation')
        demand(set(aggregations[cut]) == set(libs), 'aggregation libraries')
    id_gates = []
    for lib, meta in libs.items():
        source = ROOT / 'revision/wp4/s07k_v4/tdpcs' / lib
        manifest = b.rows(source / 'read_manifest.csv')
        lengths = {k: int(r['read_length']) for k, r in unique(manifest, lambda r: r['read_id'], 'read manifest').items()}
        n = int(den[lib]['post_host_pre_length'])
        demand(n > 0 and len(lengths) == n, 'manifest denominator ' + lib)
        prep, status, conf = (b.js(source / p) for p in ('preprocessing.json', 'status.json', 'resolved_config.json'))
        demand(prep['post_host_reads'] == prep['abundance_denominator'] == n, 'primary exposure')
        demand(status['status'] == 'evidence_complete', 'primary status')
        ids = {cut: {rid for rid, length in lengths.items() if length >= cut} for cut in (100, 150, 200, 300, 500)}
        short_ids = ids[100] - ids[200]
        demand(not (ids[100] - ids[150]) & (ids[150] - ids[200]) and not short_ids & ids[200], 'strata overlap')
        demand(status['eligible_reads'] == len(ids[200]) == int(den[lib]['eligible_ge200']), 'eligible count')
        epi = ROOT / 'revision/wp4/s07k_v4/reports' / lib / 'epi2me'
        native = b.js(epi / 'NATIVE_IMPORT.json')
        common_import = b.js(epi / 'COMMON_IMPORT.json')
        for imp in (native, common_import):
            demand(identity(imp['contract']['payload']) == imp['contract']['id'], 'EPI import contract identity')
        payload = native['contract']['payload']
        total = sum(int(r['native_count']) for r in native['rows'])
        demand(total == payload['native_table_total'] == int(den[lib]['native_table_total']), 'full native denominator including off-scope')
        demand(payload['common_denominator'] == n and payload['eligible_reads'] == len(ids[200]), 'native/common exposures')
        for r in native['rows']:
            demand(r['native_table_total'] == total, 'native row denominator')
            for f,call in r['native_calls'].items():
                demand(call == int(int(r['native_count']) > round(float(f)*total)), 'native member strict rounding')
        sweep = {(r['taxid'],float(r['cutoff_fraction'])):r for r in b.rows(epi / 'COMMON_GROUP_SWEEP.tsv')}
        imported = {(r['taxid'],float(r['cutoff_fraction'])):r for r in common_import['common_sweep']}
        demand(set(sweep) == set(imported), 'common import/sweep keys')
        for key,r in sweep.items():
            for field in ('estimated_reads','common_denominator','call'):
                demand(int(r[field]) == int(imported[key][field]), 'common import/sweep content')
        demand(all(int(r['eligible']) == int(lengths[r['read_id']] >= 200) for r in manifest), 'manifest eligibility')
        primary = read_ledger(b, source / 'evidence.csv', ids[200], lengths)
        short = read_ledger(b, short_root / 'evidence' / lib / 'evidence.csv', short_ids, lengths)
        extraction = b.js(short_root / 'evidence' / lib / 'EXTRACTION.json')
        search = b.js(short_root / 'evidence' / lib / 'SEARCH_SETTINGS.json')
        expected = dict(denominator=n, short_reads=len(short_ids), primary_reads=len(ids[200]), overlap=0,
                        short_ids_sha256=identity(sorted(short_ids)), primary_ids_sha256=identity(sorted(ids[200])))
        for k, v in expected.items():
            demand(extraction[k] == v, 'extraction ' + lib + ' ' + k)
        demand(search['frozen_config_sha256'] == b.entries[str(source / 'resolved_config.json')]['sha256'], 'frozen search config')
        demand(not search['new_host_pass'], 'new host pass')
        for k in ('blast_search', 'blast_db', 'kraken_db'):
            demand(search[k] == conf[k], 'search equality ' + k)
        for cut in (100, 150):
            folder = merge / ('cutoff_' + str(cut)) / 'evidence' / lib
            receipt = b.js(folder / 'UNION_RECEIPT.json')
            demand(receipt['merge_rule_sha256'] == rule['sha256'] and receipt['merged_reads'] == len(ids[cut]), 'union identity')
            for k, v in extraction.items():
                demand(receipt[k] == v and aggregations[cut][lib][k] == v, 'union extraction/aggregation ' + lib + ' ' + k)
            union = read_ledger(b, folder / 'evidence.csv', ids[cut], lengths)
            demand(all(row == (primary.get(rid) or short[rid]) for rid, row in union.items()), 'changed source ledger row ' + lib)
        for cut in (300, 500):
            receipt = b.js(Path(lock['populations']['cutoff_input_roots'][str(cut)]) / 'reports' / lib / 'SUBSET_RECEIPT.json')
            demand(receipt['denominator'] == n and receipt['eligible_reads'] == len(ids[cut]), 'C01 exposure')
            for arm in ARMS:
                ar = receipt['arms'][arm]
                contract = b.js(ROOT / 'revision/wp4/s07k_v4/reports' / lib / arm / 'feature_contract.json')
                demand(ar['selected_ids_sha256'] == identity(sorted(ids[cut])), 'C01 selected IDs')
                demand(ar['source_contract'] == contract['id'] and ar['subset_contract'] == dict(cutoff_bp=cut, inclusive=True, source_search_cutoff=200, no_reclassification=True), 'C01 source contract')
        id_gates.append(dict(library_id=lib, N=n, primary_ids=len(primary), short_ids=len(short),
                             selected={str(k):len(v) for k,v in ids.items()},
                             short_ids_sha256=expected['short_ids_sha256'], primary_ids_sha256=expected['primary_ids_sha256'],
                             disjoint=True, union_rows_unchanged=True, passed=True))
        print('read IDs/receipts', lib, 'PASS', flush=True)
    candidate_gates = []
    expected_taxa = set(lock['populations']['expected_taxids'])
    policy = b.js(ROOT / 'revision/inputs/ANALYSIS_POLICY_S07.json')
    demand(set(policy['expected_taxids']) == expected_taxa, 'truth scope')
    for cut, root in lock['populations']['cutoff_input_roots'].items():
        root = Path(root)
        common = unique(b.rows(root / 'evaluation/COMMON_EVALUATION.tsv'), lambda r:(r['library_id'],r['taxid'],r['method']), 'COMMON_EVALUATION')
        for r in common.values():
            demand(int(r['truth']) == int(libs[r['library_id']]['bucket'] != 'c0' and r['taxid'] in expected_taxa), 'truth label')
        for arm in ARMS:
            feat = unique(b.rows(root / 'inputs' / (arm+'.csv')), lambda r:(r['library_id'],r['taxid']), 'feature')
            oof = unique(b.rows(root / 'models' / arm / 'outer_predictions.csv'), lambda r:(r['library_id'],r['taxid']), 'OOF')
            demand(set(feat) <= set(oof), 'missing OOF for existing feature')
            for key, r in feat.items():
                n = int(den[key[0]]['post_host_pre_length'])
                x = int(r['count_1' if arm=='kraken' else 'count_2' if arm=='blast' else 'union_count'])
                demand(int(r['denominator']) == n and 0 <= x <= n and x == int(r['union_count']), 'count/exposure')
                demand(r['taxid'] not in policy['exclude_taxids']+['76859'] and r['arm'] == arm, 'scope/group/arm')
                k,bcount,u,concord = (int(r[f]) for f in ('count_1','count_2','union_count','concordant_count'))
                demand(max(k,bcount) <= u <= k+bcount and u == k+bcount-concord, 'unique read union/concordance identity')
            for key, r in oof.items():
                demand(r['fold'] == libs[key[0]]['flowcell_id'] == r['group_id'], 'outer heldout fold')
                demand(0 <= float(r['predicted_prob']) <= 1, 'model score')
                c = common.get((*key, arm+'_glmm'))
                demand(c is not None and int(c['call']) == int(r['trusted']), 'OOF/evaluation call mismatch')
            candidate_gates.append(dict(cutoff_bp=int(cut), arm=arm, feature_keys=len(feat), oof_keys=len(oof), passed=True))
    report.update(status='PASS', finished_at=now(), seconds=time.monotonic()-started,
                  total_bytes=sum(e['size_bytes'] for e in b.manifest['files']),
                  receipt_links=receipt_links, read_ID_gates=id_gates, candidate_fold_gates=candidate_gates,
                  scope='All 1255 hashes/sizes, bound receipt links, full manifest/primary/short/cumulative IDs and unchanged rows; no FASTQ or classification.',
                  historical_receipt_limit='Unbound historical receipt targets are not newly required data; no claim of exhaustive historical source/reference byte identity.',
                  external_data_paths_opened=sorted(b.opened), performance_calculated=False)
    save(P3 / 'results/INPUT_AND_FOLD_GATES.json', report)
    print('INPUT_AND_FOLD_GATES PASS', report['seconds'], flush=True)


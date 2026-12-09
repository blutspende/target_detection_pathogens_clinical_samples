"""Locked NC4_MIN3 comparison, always explicit baseline and comparison calls.

No alternate unvalidated veto exists. Sensitivities are the frozen P2 variants.
"""
from fractions import Fraction
from guard_v4 import demand
from contracts_v4 import binary

RULES = dict(NC4_MIN3=(4, 3), S_RATIO2=(2, 3), S_RATIO8=(8, 3), S_MIN1=(4, 1), S_POOL=(4, 3))


def gate(x, n, xc, nc, R=4, min_count=3):
    demand(all(type(v) is int for v in (x, n, xc, nc, R, min_count)) and
           n > 0 and nc > 0 and 0 <= x <= n and 0 <= xc <= nc and R > 0 and min_count > 0,
           'invalid count/exposure')
    return x >= min_count and (2*x+1)*(nc+1) >= R*(2*xc+1)*(n+1)


def control_ids(lib, libs, rule='NC4_MIN3'):
    demand(rule in RULES, 'unknown locked rule')
    target = libs[lib]
    demand(target['bucket'] in ('c0', 'c1', 'c2', 'c3', 'c4', 'c5'), 'unknown concentration')
    if target['bucket'] == 'c0' or rule == 'S_POOL':
        result = sorted(k for k, r in libs.items() if r['bucket'] == 'c0'
                        and r['flowcell_id'] != target['flowcell_id'] and r['donor_id'] != target['donor_id'])
    else:
        result = [k for k, r in libs.items() if r['bucket'] == 'c0'
                  and r['donor_id'] == target['donor_id'] and r['flowcell_id'] == target['flowcell_id']]
        demand(len(result) == 1, 'missing/duplicate paired control')
    demand(result and lib not in result, 'invalid control pool')
    return result


def validate_design(libs):
    for lib, row in libs.items():
        demand(row['library_id'] == lib and all(row.get(k) for k in ('donor_id', 'flowcell_id', 'bucket')), 'incomplete design')
        demand({r['flowcell_id'] for r in libs.values() if r['donor_id'] == row['donor_id']} == {row['flowcell_id']}, 'donor spans physical blocks')
        demand(binary(row['is_control']) == (row['bucket'] == 'c0'), 'control role/concentration mismatch')
        demand(row.get('control_material') == 'unspiked_whole_blood' if row['bucket'] == 'c0' else True,
               'control material must be declared; blank/NTC equivalence unvalidated')


def compare(lib, taxid, arm, cutoff, libs, denominators, features, prediction,
            mode='annotate', rule='NC4_MIN3', provenance=None):
    demand(mode in ('annotate', 'filter', 'paired_outputs', 'hard_veto'), 'explicit control decision mode required')
    demand(rule == 'NC4_MIN3', 'only locked NC4_MIN3 selectable for decision; sensitivities report-only')
    demand(arm in ('kraken', 'blast', 'tdpcs'), 'unknown arm')
    base = int(binary(prediction['trusted']))
    supported = binary(prediction['supported'])
    out = dict(library_id=lib, taxid=taxid, arm=arm, cutoff_bp=cutoff, rule=rule, R=4, min_count=3,
               base_call=base, supported=supported, model_score=float(prediction['predicted_prob']),
               model_threshold=prediction['threshold'], decision_mode=mode, provenance=provenance,
               production_veto_recommended=False, status='not_evaluable', control_gate=None,
               nc4_call=None, final_call=None, veto_reason=None)
    try:
        controls = control_ids(lib, libs, rule)
        field = 'count_1' if arm == 'kraken' else 'count_2' if arm == 'blast' else 'union_count'
        def count(sample):
            demand(sample in features, 'missing control/sample feature table')
            value = features[sample].get(taxid, {}).get(field, 0)
            demand(type(value) is int, 'count must be integer')
            return value
        x, n = count(lib), denominators[lib]
        xc, nc = sum(count(c) for c in controls), sum(denominators[c] for c in controls)
        passed = gate(x, n, xc, nc)
        demand(supported or x == 0, 'support/feature contradiction')
        sample_rate, control_rate = Fraction(2*x+1, 2*(n+1)), Fraction(2*xc+1, 2*(nc+1))
        out.update(status='evaluable', control_ids=controls, x_s=x, N_s=n, x_C=xc, N_C=nc,
                   sample_rate=float(sample_rate), control_rate=float(control_rate),
                   enrichment=float(sample_rate/control_rate), control_gate=passed, nc4_call=int(base and passed),
                   # Annotation preserves the unfiltered sample-taxon decision.
                   final_call=int(base and passed) if mode in ('filter','hard_veto') else base,
                   veto_reason='base_model_negative' if not base else 'min_count' if x < 3 else 'enrichment' if not passed else 'retained',
                   low_support=x < 3, control_reference_reads=nc, control_pool_size=len(controls),
                   sample_pseudocount_fraction=1/(2*x+1), control_pseudocount_fraction=1/(2*xc+1))
    except (ValueError, KeyError) as exc:
        out['veto_reason'] = 'not_evaluable: ' + str(exc)
    return out

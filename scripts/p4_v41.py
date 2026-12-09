"""Inference only for frozen P4 outer-complement choices; never fit or select.

Feature algebra: P4 analysis/p4_analysis.py:nc,predict_locked. The lock is
an OOF benchmark artifact, not a deployment model for unseen flowcells.
"""
import math
from guard_v4 import demand
from legacy_adapter import arm as canonical_arm


def validate_lock(lock):
    demand(lock['status'] == 'LOCKED' and lock['primary_method'] == 'P4_NESTED_NC', 'P4 lock status/method')
    demand(lock['length_cutoff_bp'] == 200, 'P4 supports frozen >=200 only')
    choices = {}
    for c in lock['parameters']:
        key = (c['outer_test'], canonical_arm(c['arm']))
        demand(key not in choices, 'duplicate P4 choice')
        demand(c['outer_test'] not in c['inner_metrics']['inner_training_blocks'], 'P4 outer leakage')
        if c.get('final_fit'):
            demand(set(c['final_fit']['training_blocks']) == set(c['inner_metrics']['inner_training_blocks']), 'P4 final-fit leakage')
            demand(c['final_fit']['status'] == 'OK', 'P4 fit not valid')
        choices[key] = c
    return choices


def predict(choice, annotation, feature, base_score, base_supported):
    import numpy as np
    from scipy.special import expit, logit
    from scipy.stats import nbinom
    x,n,xc,nc = [annotation[k] for k in ('x_s','N_s','x_C','N_C')]
    present = feature is not None
    trial = choice['variant']
    if trial is None:
        return dict(p4_score=None, p4_supported=False, p4_call=0, p4_reason='no_feasible_inner_choice')
    E = (x+.5)*(nc+1)/((xc+.5)*(n+1))
    support = present
    if trial.startswith('GLM'):
        raw = [float((feature or {}).get(k,0)) for k in
               ('log1p_kraken_per_million','log1p_blast_per_million','concordant_fraction')]
        surprise = min(700., -float(nbinom.logsf(x-1,xc+.5,(nc+1)/(nc+1+n))))
        row = np.array(raw + [math.log1p(1e6*xc/nc), math.log(E), math.log(n/nc), surprise])
        f = choice['final_fit']
        if trial.startswith('GLM_BASE'): row = row[:3]
        z = (row-np.array(f['standard_mean']))/np.array(f['standard_sd'])
        demand(np.isfinite(z).all(), 'P4 nonfinite features')
        # np.dot on one row is the frozen fixed-effect algebra, no optimizer.
        if trial == 'GLMM_NC':
            b = f['fixed_coefficients']; coef = [b['(Intercept)']]+[b.get(f'z{i}',0.) for i in range(1,8)]
        else: coef = f['coefficients']
        score = float(expit(np.r_[1.,z]@np.array(coef)))
    elif trial == 'RATE': score = math.log1p(x*1e6/n)
    elif trial in ('FROZEN','SOFT025','SOFT1') or trial.startswith('HARD_'):
        support = support and base_supported
        score = base_score
        if trial.startswith('SOFT'):
            alpha = .25 if trial=='SOFT025' else 1
            score = float(logit(np.clip(base_score,1e-14,1-1e-14)))-alpha*max(0.,-math.log(E))
        if trial.startswith('HARD_'):
            from negctrl_v4 import gate
            R,m = int(trial.split('_')[1][1:]),int(trial.split('_')[2][1:])
            support = support and gate(x,n,xc,nc,R,m)
    else:
        raise ValueError('unsupported P4 locked variant: '+trial)
    call = int(support and score >= choice['threshold'])
    return dict(p4_score=score if support else None, p4_supported=bool(support), p4_call=call,
                p4_reason='retained' if call else 'unsupported' if not support else 'below_locked_threshold')

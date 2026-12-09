import collections, math, random

def metrics(rows):
    # Each donor contributes its mean per-library counts, then donors are equal.
    donors=collections.defaultdict(list)
    for r in rows:donors[(r['cluster_draw'],r['donor_id'])].append(r)
    tp=fp=fn=0.;donor_briers=[]
    for d,rs in donors.items():
        nlib=len({r['library_id'] for r in rs});w=1/nlib/len(donors)
        for r in rs:
            y=int(r['truth']);call=int(r['call']);tp+=w*y*call;fp+=w*(1-y)*call;fn+=w*y*(1-call)
        libraries=collections.defaultdict(list)
        for r in rs:libraries[r['library_id']].append(r)
        library_briers=[]
        for library in libraries.values():
            probabilities=[r.get('probability') for r in library]
            present=[float(x) for x in probabilities if x is not None]
            if any(not math.isfinite(x) or not 0<=x<=1 for x in present):raise ValueError('Invalid Brier probability')
            # Missing probabilities do not silently drop taxa/libraries/donors.
            # Abundance methods have no probabilities; their Brier remains NA.
            library_briers.append(None if len(present)!=len(library) else
                sum((float(r['probability'])-int(r['truth']))**2 for r in library)/len(library))
        donor_briers.append(None if any(x is None for x in library_briers) else
                            sum(library_briers)/len(library_briers))
    brier=None if not donor_briers or any(x is None for x in donor_briers) else sum(donor_briers)/len(donor_briers)
    return dict(recall=tp/(tp+fn) if tp+fn else None,ppv=tp/(tp+fp) if tp+fp else None,
                background_calls_per_library=fp,brier=brier)

def paired_cluster_ci(rows,methods,replicates=10000,seed=20261129):
    groups=sorted({r['flowcell_id'] for r in rows})
    if len(groups)!=6:raise ValueError('Primary uncertainty requires all six physical-flowcell blocks')
    indexes={g:[r for r in rows if r['flowcell_id']==g] for g in groups};rng=random.Random(seed)
    def evaluate(draw):
        sampled=[dict(r,cluster_draw=i) for i,g in enumerate(draw) for r in indexes[g]]
        return {m:metrics([r for r in sampled if r['method']==m]) for m in methods}
    actual=evaluate(groups);samples=[evaluate(rng.choices(groups,k=6)) for _ in range(replicates)]
    intervals={}
    for m in methods:
        intervals[m]={}
        for key in actual[m]:
            v=sorted(s[m][key] for s in samples if s[m][key] is not None)
            defined=actual[m][key] is not None
            intervals[m][key]=dict(estimate=actual[m][key],lower=v[int(.025*(len(v)-1))] if v and defined else None,upper=v[int(.975*(len(v)-1))] if v and defined else None,defined_resamples=len(v))
    return dict(methods=intervals,paired_draws=True,clusters=6,replicates=replicates,seed=seed,warning='descriptive percentile intervals with only six dependent technical blocks; no clinical/external validation')

import math

def interval(point,values):
    v=sorted(x for x in values if x is not None)
    return dict(estimate=point,lower=v[int(.025*(len(v)-1))] if v and point is not None else None,
        upper=v[int(.975*(len(v)-1))] if v and point is not None else None,defined_resamples=len(v))

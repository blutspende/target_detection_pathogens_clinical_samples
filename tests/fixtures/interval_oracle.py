import math

def interval(point,values):
    v=sorted(x for x in values if x is not None)
    return dict(estimate=point,lower=v[int(.025*(len(v)-1))] if v and point is not None else None,
        upper=v[int(.975*(len(v)-1))] if v and point is not None else None,defined_resamples=len(v))

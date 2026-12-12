"""Comparable residual-power metrics in normalized toy units."""
import numpy as np
from .paths import finite_array


def attenuation_db(off, on, floor=1e-20):
    a,b = finite_array(off,1),finite_array(on,1)
    if a.shape != b.shape or not np.isfinite(floor) or floor <= 0:
        raise ValueError("incomparable metric inputs")
    p,q = float(np.mean(a*a)),float(np.mean(b*b))
    if not np.isfinite(p) or not np.isfinite(q) or min(p,q) <= floor:
        return None  # no fabricated huge dB when denominator below floor
    return float(10*np.log10(p/q))

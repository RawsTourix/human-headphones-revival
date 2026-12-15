"""Compare normalized measurements with shared fixtures and calibration."""
import numpy as np


def level_steps(levels_db, output_db):
    """Axis 0 = input steps, last axis = frequencies, matched order."""
    x, y = np.asarray(levels_db, float), np.asarray(output_db, float)
    if (x.ndim != 1 or y.ndim != 2 or len(x) != len(y) or len(x) < 2
            or not np.isfinite(x).all() or not np.isfinite(y).all()
            or np.any(np.diff(x) <= 0) or y.shape[1] < 1):
        raise ValueError('finite rising levels and matched bands')
    delta = np.diff(y, axis=0)-np.diff(x)[:, None]
    common = np.median(delta, axis=1, keepdims=True)
    return dict(compression_db=-common[:, 0], spectral_change_db=delta-common)


def routing(H, direct, floor):
    """Complex [..., probe, input] matrix, direct probe indices per input."""
    h = np.abs(np.asarray(H))
    if (h.ndim < 2 or h.shape[-1] != len(direct) or floor <= 0
            or any(i < 0 or i >= h.shape[-2] for i in direct) or not direct
            or not np.isfinite(floor) or not np.isfinite(h).all()):
        raise ValueError("bad matrix")
    peaks = np.stack([h[..., i, j] for j, i in enumerate(direct)], axis=-1)
    if np.any(peaks <= floor):
        raise ValueError('direct path unresolved')
    return 20*np.log10(peaks[..., None, :]/np.maximum(h, floor)), h <= floor

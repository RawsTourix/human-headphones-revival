"""Analyze synchronous steady-tone captures offline. NumPy only, no audio I/O."""
import json
import sys
import numpy as np


def measure(samples, fs, hz):
    # Column zero is the recorded reference. The others are microphone probes.
    x = np.asarray(samples, dtype=float)
    if (x.ndim != 2 or x.shape[1] < 2 or not np.isfinite(x).all()
            or not np.isfinite([fs, hz]).all() or not 0 < 6 * hz < fs
            or len(x)*hz < 10*fs or np.max(abs(x)) >= 1):
        raise ValueError("need >=10 periods, 3 harmonics below Nyquist, finite peaks <1 FS")
    phase = 2*np.pi*hz*np.arange(len(x))/fs
    basis = [np.ones_like(phase)]
    for k in range(1, 4):
        basis.extend((np.cos(k*phase), np.sin(k*phase)))
    a = np.column_stack(basis)
    b, _, rank, _ = np.linalg.lstsq(a, x, rcond=None)
    tone = b[1::2] - 1j*b[2::2]
    if rank != 7 or abs(tone[0, 0]) < 1e-8:
        raise ValueError("missing reference or degenerate fit")
    residual = np.mean((x-a@b)**2, axis=0)**0.5
    result = []
    for i, z in enumerate(tone[0]):
        ratio = z/tone[0, 0]
        valid = abs(z) > max(1e-8, 10*residual[i])
        result.append(dict(peak_fs=float(max(abs(x[:, i]))),
                           residual_rms=float(residual[i]), resolved=bool(valid),
                           gain_db=float(20*np.log10(abs(ratio))) if valid else None,
                           phase_deg=float(np.angle(ratio, deg=True)) if valid else None,
                           thd23=float(np.linalg.norm(tone[1:, i])/abs(z)) if valid else None))
    if not result[0]['resolved']:
        raise ValueError("poor reference")
    return result


if __name__ == '__main__':
    with np.load(sys.argv[1], allow_pickle=False) as data:
        print(json.dumps(measure(data['samples'], float(data['fs']), float(data['hz'])),
                         allow_nan=False, indent=2))

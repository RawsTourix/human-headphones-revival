"""DriverResponse benchmark. Synthetic impulse through 4 x 10 measured IRs."""
from pathlib import Path
import hashlib
import json
import sys
import h5py
import numpy as np
from scipy.signal import freqz
from measurement_lab import analyze

EXPECTED = '662f6c88aae9123554ec1a3a148618c838443e4daaef5897132b8a190347abc1'


def replay(path, folder):
    if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED:
        raise ValueError("expected Hearpiece DV0001 fitting 1")
    with h5py.File(path) as f:
        raw = f['Data.IR'][:].reshape(40, 756).T
        fs = float(f['Data.SamplingRate'][0])
    scale = .4/max(1., abs(raw).max())
    samples = np.column_stack([np.eye(len(raw), 1), raw])*scale
    meta = dict(session='dv0001-ir-1', origin='Hearpiece reference impulse', mode=None,
                channels=['ref']+[f'{i}:{j}' for i in range(4) for j in range(10)],
                calibration=dict(scale=scale, sofahash=EXPECTED), profile='raw indices',
                events=[])
    source, result = folder/'iv-ir.npz', folder/'iv-response.npz'
    with source.open('xb') as out:
        np.savez_compressed(out, samples=samples, fs=fs, meta=json.dumps(meta))
    analyze(source, result)
    with np.load(result, allow_pickle=False) as r:
        err = float(abs(r['ir'][:len(raw)]-raw).max())
        indices = np.arange(0, len(r['hz']), 13)
        h = r['H'][indices]
        ref = np.column_stack([freqz(row, worN=r['hz'][indices], fs=fs)[1] for row in raw.T])
        mask = r['valid'][indices]
        diff = float(abs(h[mask]-ref[mask]).max())
        if not (mask.sum() > 2000 and err < 1e-9 and diff < 1e-8):
            raise ValueError((err, diff))
        print(json.dumps(dict(ir_error=err, freq_error=diff, bins=int(mask.sum()))))


if __name__ == '__main__':
    replay(Path(sys.argv[1]), Path(sys.argv[2]))

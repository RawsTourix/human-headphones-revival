"""Offline synchronous measurements, normalized samples, channels last."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy import signal
from scipy.fft import next_fast_len

if __package__:
    from .fixture_tone import measure
else:
    from fixture_tone import measure


def capture(x, fs):
    x = np.asarray(x)
    if (x.ndim != 2 or x.shape[1] < 2 or len(x) < 32 or not np.isrealobj(x)
            or not np.isfinite(fs) or fs <= 0 or not np.isfinite(x).all()
            or np.max(np.abs(x.astype(float))) >= 1 or not np.any(x[:, 0])):
        raise ValueError("invalid capture, clipped or missing reference")
    return x.astype(float)


def response(samples, fs, segment=None, floor=1e-8):
    """Sweep/impulse with tails (segment=None), or stationary Welch H1."""
    x = capture(samples, fs)
    if not 0 < floor < 1:
        raise ValueError("power floor")
    ref, y = x[:, :1], x[:, 1:]
    if segment is None:
        n = next_fast_len(2*len(x))
        f = np.fft.rfftfreq(n, 1/fs)
        a, b = np.fft.rfft(ref, n, axis=0), np.fft.rfft(y, n, axis=0)
        p, cross = abs(a)**2, a.conj()*b
        coh = np.full(b.shape, np.nan)
    else:
        if not isinstance(segment, int) or not 16 <= segment <= len(x)//4:
            raise ValueError("need at least four segments")
        n = segment
        opts = dict(fs=fs, window='hann', nperseg=n, noverlap=n//2, axis=0)
        f, p = signal.welch(ref, **opts)
        _, q = signal.welch(y, **opts)
        _, cross = signal.csd(ref, y, **opts)
        coh = np.divide(abs(cross)**2, p*q, out=np.zeros_like(q), where=p*q > 0)
    if p.max() == 0:
        raise ValueError("no excitation")
    valid = np.broadcast_to(p >= p.max()*floor, cross.shape).copy()
    if segment is not None:
        valid &= coh >= .9
    h = np.divide(cross, p, out=np.zeros_like(cross), where=valid)
    ir = np.fft.irfft(h, n, axis=0)
    valid &= abs(h) > 1e-12
    h[~valid] = np.nan
    phase = np.full(h.shape, np.nan)
    gd = phase.copy()
    for c, col in enumerate(valid.T):
        edges = np.flatnonzero(np.diff(np.r_[False, col, False]))
        for lo, hi in edges.reshape(-1, 2):
            a = np.unwrap(np.angle(h[lo:hi, c]))
            phase[lo:hi, c] = a
            if hi-lo > 2:
                gd[lo:hi, c] = -np.gradient(a, 2*np.pi*f[lo:hi])
    return dict(hz=f, H=h, db=20*np.log10(abs(h)), phase_rad=phase,
                delay_s=gd, ir=ir, valid=valid, coherence=coh)


def drift(samples, fs, limit):
    """Approximate drift with a broadband pilot and fixed physical delay."""
    x = capture(samples, fs)
    width = len(x)//4
    if not 0 < limit < width//2:
        raise ValueError("lag search")
    lags = []
    for i in (0, len(x)-width):
        z = x[i:i+width]
        out = []
        for y in z[:, 1:].T:
            r = abs(signal.correlate(y, z[:, 0], method='fft'))
            win = r[width-1-limit:width+limit]
            if not win.max() or win.max() < .4*np.linalg.norm(y)*np.linalg.norm(z[:, 0]):
                raise ValueError("weak pilot")
            k = int(win.argmax())
            if k in (0, 2*limit):
                raise ValueError("peak at search boundary")
            out.append(k-limit)
        lags.append(np.array(out))
    return lags[0], (lags[1]-lags[0])*1e6/(len(x)-width)


def distortion(samples, fs, hz):
    x = capture(samples, fs)
    report = measure(x, fs, hz)
    for y, row in zip(x.T, report):
        row['thdn'] = None
        if row['resolved']:
            # Full-band residual after DC + fundamental fit.
            t = 2*np.pi*hz*np.arange(len(x))/fs
            a = np.column_stack([np.ones(len(t)), np.cos(t), np.sin(t)])
            b = np.linalg.lstsq(a, y, rcond=None)[0]
            row['thdn'] = float(np.linalg.norm(y-a@b)/np.linalg.norm(a[:, 1:]@b[1:]))
    return report


def imd(samples, fs, f1, f2):
    x = capture(samples, fs)
    freqs = np.array([f1, f2, 2*f1-f2, 2*f2-f1])
    if (not np.isfinite(freqs).all() or not 0 < f1 < f2 or
            min(freqs) <= 0 or max(freqs) >= fs/2 or min(f1, f2-f1)*len(x)/fs < 10):
        raise ValueError("unresolved third-order products")
    t = 2*np.pi*np.arange(len(x))[:, None]*freqs/fs
    a = np.column_stack([np.ones(len(x)), np.cos(t), np.sin(t)])
    b = np.linalg.lstsq(a, x, rcond=None)[0]
    power = b[1:5]**2 + b[5:]**2
    if np.any(power[:2] < 1e-16):
        raise ValueError("missing carrier")
    return np.sqrt(power[2:].sum(axis=0)/power[:2].sum(axis=0))


def mix_stats(parts):
    x = np.asarray(parts, float)
    if x.ndim != 2 or not x.size or not np.isfinite(x).all():
        raise ValueError('components')
    z = x.sum(axis=1)
    return dict(peak=float(max(abs(z))), rms=float(np.mean(z*z)**.5),
                overload=int(np.count_nonzero(abs(z) >= 1)))


def compare(a, b):
    """b minus a, identical probe order, calibration and sample rate required."""
    if a['H'].shape != b['H'].shape or not np.array_equal(a['hz'], b['hz']):
        raise ValueError("incompatible grids")
    return b['db']-a['db'], b['H']-a['H']


def analyze(source, target):
    with np.load(source, allow_pickle=False) as d:
        meta = json.loads(str(d['meta']))
        x, fs = d['samples'], float(d['fs'])
    if (not {'session', 'origin', 'mode', 'channels', 'calibration', 'profile', 'events'} <= meta.keys()
            or x.ndim != 2 or len(meta['channels']) != x.shape[1]):
        raise ValueError("missing metadata")
    result = response(x, fs, meta.get('segment'))
    meta['input_sha256'] = hashlib.sha256(Path(source).read_bytes()).hexdigest()
    with Path(target).open('xb') as out:
        np.savez_compressed(out, meta=json.dumps(meta), fs=fs, **result)


if __name__ == '__main__':
    analyze(*sys.argv[1:])

"""Synthetic offline streaming/state and alignment control, no audio I/O."""
import numpy as np
from scipy import signal
import scipy


def experiment():
    x = np.random.default_rng(1528).standard_normal(4096)
    sos = signal.butter(4, 0.2, output='sos')
    reference = signal.sosfilt(sos, x)
    results = {}
    for width in (1, 37, 256, 1000):
        state = np.zeros((len(sos), 2))
        blocks, reset = [], []
        for i in range(0, len(x), width):
            block = x[i:i+width]
            y, state = signal.sosfilt(sos, block, zi=state)
            blocks.append(y)
            reset.append(signal.sosfilt(sos, block))
        continuous = np.max(np.abs(reference - np.concatenate(blocks)))
        broken = np.max(np.abs(reference - np.concatenate(reset)))
        if continuous > 1e-12 or broken <= 1e-6:
            raise AssertionError(width)
        results[width] = [float(continuous), float(broken)]
    delayed = np.pad(-reference, (73, 0))
    corr = signal.correlate(delayed, reference)
    peak = np.argmax(np.abs(corr))
    lag = signal.correlation_lags(len(delayed), len(reference))[peak]
    if lag != 73 or corr[peak] >= 0:
        raise AssertionError('alignment')
    return dict(scipy=scipy.__version__, numpy=np.__version__, errors=results,
                lag=int(lag), polarity=-1)


if __name__ == '__main__':
    print(experiment())

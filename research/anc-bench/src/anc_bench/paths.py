"""Effective digital paths for synthetic single-actuator experiments."""
from dataclasses import dataclass
import numpy as np


def finite_array(value, ndim):
    a = np.array(value, dtype=np.float64, copy=True)
    if a.ndim != ndim or any(n == 0 for n in a.shape) or not np.all(np.isfinite(a)):
        raise ValueError("expected nonempty finite array")
    return a


def push(history, value):
    """Newest first; state persists between blocks."""
    history[..., 1:] = history[..., :-1]
    history[..., 0] = value


@dataclass(frozen=True)
class PathBank:
    primary: np.ndarray  # receiver, source, tap
    driver: np.ndarray   # receiver, tap; tap zero MUST be zero
    references: int
    sample_rate: int = 44100

    def __post_init__(self):
        p, g = finite_array(self.primary, 3), finite_array(self.driver, 2)
        if not isinstance(self.references, int) or self.references < 1:
            raise ValueError("references")
        if p.shape[0] != self.references + 2 or g.shape[0] != p.shape[0]:
            raise ValueError("receiver order: references, error, evaluation")
        if g.shape[1] < 2 or np.any(g[:, 0] != 0):
            raise ValueError("driver paths must be strictly causal")
        if not isinstance(self.sample_rate, int) or self.sample_rate <= 0:
            raise ValueError("sample rate")
        p.setflags(write=False)
        g.setflags(write=False)
        object.__setattr__(self, "primary", p)
        object.__setattr__(self, "driver", g)


class AcousticPlant:
    def __init__(self, paths):
        self.paths = paths
        self.source_history = np.zeros(paths.primary.shape[1:])
        self.driver_history = np.zeros(paths.driver.shape[1] - 1)

    def observe(self, source):
        push(self.source_history, source)
        return (np.einsum("rst,st->r", self.paths.primary, self.source_history)
                + self.paths.driver[:, 1:] @ self.driver_history)

    def apply(self, command):
        push(self.driver_history, command)

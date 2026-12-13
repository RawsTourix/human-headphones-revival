"""Causal FxLMS/FxNLMS and provisional constant-gain feedback."""
from dataclasses import dataclass
import numpy as np
from .paths import finite_array, push


@dataclass(frozen=True)
class ControlConfig:
    mode: str = "fxnlms"  # off, fixed, fxlms, fxnlms, feedback, hybrid
    taps: int = 16
    mu: float = 0.05
    epsilon: float = 1e-8
    leakage: float = 0.
    feedback_gain: float = 0.
    weight_limit: float = 8.
    min_power: float = 1e-12
    command_limit: float = 1.

    def __post_init__(self):
        if self.mode not in {"off","fixed","fxlms","fxnlms","feedback","hybrid"}:
            raise ValueError("mode")
        if not isinstance(self.taps, int) or self.taps < 1:
            raise ValueError("taps")
        vals = [self.mu,self.epsilon,self.leakage,self.feedback_gain,
                self.weight_limit,self.min_power,self.command_limit]
        if not np.all(np.isfinite(vals)):
            raise ValueError("nonfinite configuration")
        if (self.mu < 0 or self.epsilon <= 0 or not 0 <= self.leakage < 1
                or self.feedback_gain < 0 or self.weight_limit <= 0
                or self.min_power < 0 or self.command_limit <= 0):
            raise ValueError("invalid bounds")
        if self.mode not in {"feedback","hybrid"} and self.feedback_gain != 0:
            raise ValueError("feedback gain requires feedback or hybrid mode")


class FilteredReference:
    """S_eff=S/(1+gain*S); S is strictly causal, in digital units."""
    def __init__(self, secondary, references, gain):
        self.s = finite_array(secondary, 1)
        if len(self.s) < 2 or self.s[0] != 0:
            raise ValueError("secondary model must be strictly causal")
        self.gain = float(gain)
        # Polynomial in z: z^N + gain*s[1]*z^(N-1)+...
        self.poles = np.roots(np.r_[1., gain*self.s[1:]])
        if np.any(np.abs(self.poles) >= 1.):
            raise ValueError("unstable nominal scalar feedback model")
        self.x = np.zeros((references, len(self.s)-1))
        self.y = np.zeros_like(self.x)

    def step(self, x):
        y = (self.x-self.gain*self.y) @ self.s[1:]
        push(self.x, x)
        push(self.y, y)
        return y


class Controller:
    def __init__(self, config, references, secondary, weights=None):
        self.config = config
        self.filter = FilteredReference(secondary, references, config.feedback_gain)
        shape = (references, config.taps)
        self.weights = np.zeros(shape) if weights is None else finite_array(weights, 2)
        if self.weights.shape != shape or np.linalg.norm(self.weights) > config.weight_limit:
            raise ValueError("initial weights")
        if config.mode != "fixed" and weights is not None:
            raise ValueError("explicit weights only for fixed baseline")
        self.x = np.zeros(shape)
        self.xf = np.zeros(shape)

    def propose(self, x, error):
        push(self.x, x)
        push(self.xf, self.filter.step(x))
        c = self.config
        ff = float(np.sum(self.weights*self.x)) if c.mode in {
            "fixed","fxlms","fxnlms","hybrid"} else 0.
        fb = -c.feedback_gain*error
        return ff, fb

    def adapt(self, error):
        c = self.config
        if c.mode not in {"fxlms","fxnlms","hybrid"}:
            return
        power = float(np.sum(self.xf*self.xf))
        if power <= c.min_power:
            return
        scale = 1. if c.mode == "fxlms" else c.epsilon+power
        w = (1.-c.leakage)*self.weights-c.mu*error*self.xf/scale
        norm = np.linalg.norm(w)
        if not np.isfinite(norm):
            raise FloatingPointError("nonfinite adaptive weights")
        if norm > c.weight_limit:
            w *= c.weight_limit/norm
        self.weights[:] = w

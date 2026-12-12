"""Sample-clock runner: one actuator; explicit model compensation, no audio I/O."""
from dataclasses import dataclass
import numpy as np
from .paths import AcousticPlant, finite_array, push
from .controllers import Controller


@dataclass
class Result:
    receivers: np.ndarray
    references: np.ndarray
    error: np.ndarray
    feedforward: np.ndarray
    feedback: np.ndarray
    applied: np.ndarray
    clipped: np.ndarray
    fault: np.ndarray
    weights: np.ndarray


class Bench:
    def __init__(self, paths, config, driver_model, weights=None):
        # The estimated model is mandatory and independent of true plant.
        model = finite_array(driver_model, 2)
        r = paths.references
        if model.shape[0] != r+1 or model.shape[1] < 2 or np.any(model[:,0] != 0):
            raise ValueError("model: reference rows then error, strict causality")
        self.plant = AcousticPlant(paths)
        self.model = model
        self.controller = Controller(config, r, model[-1], weights)
        self.config = config
        self.applied_history = np.zeros(model.shape[1]-1)
        self.music_history = np.zeros_like(self.applied_history)
        self.fault = False

    def run(self, sources, music=None):
        q = finite_array(sources, 2)
        if q.shape[1] != self.plant.paths.primary.shape[1]:
            raise ValueError("source count")
        m = np.zeros(len(q)) if music is None else finite_array(music, 1)
        if len(m) != len(q):
            raise ValueError("music length")
        r = self.plant.paths.references
        receivers = np.empty((len(q),r+2))
        refs = np.empty((len(q),r))
        err, ff, fb, applied = np.zeros((4,len(q)))
        clipped, fault = np.zeros((2,len(q)), dtype=bool)
        for k in range(len(q)):
            y = self.plant.observe(q[k])
            # Reference leakage estimate uses actual past applied command.
            x = y[:r]-self.model[:r,1:] @ self.applied_history
            # Music prediction uses the known unclipped music request.
            e = float(y[r]-self.model[r,1:] @ self.music_history)
            if not np.all(np.isfinite(y)) or not np.all(np.isfinite(x)) or not np.isfinite(e):
                raise FloatingPointError("nonfinite plant; abort offline run")
            if self.fault:
                a,b = 0.,0.
            else:
                a,b = self.controller.propose(x,e)
            raw = m[k]+a+b
            if not np.isfinite(raw):
                raise FloatingPointError("nonfinite command; abort offline run")
            v = float(np.clip(raw,-self.config.command_limit,self.config.command_limit))
            clip = v != raw
            if clip:
                # First clip is recorded, ANC disabled for all later samples.
                # Explicit reset/new Bench needed; no automatic recovery.
                self.fault = True
            elif not self.fault:
                self.controller.adapt(e)
            self.plant.apply(v)
            push(self.applied_history,v)
            push(self.music_history,m[k])
            receivers[k],refs[k],err[k] = y,x,e
            ff[k],fb[k],applied[k],clipped[k],fault[k] = a,b,v,clip,self.fault
        return Result(receivers,refs,err,ff,fb,applied,clipped,fault,
                      self.controller.weights.copy())

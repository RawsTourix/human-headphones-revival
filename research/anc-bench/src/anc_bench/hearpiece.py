"""Hearpiece V3 adapter. Explicit conservative timing, not a physical fit."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import numpy as np
from .paths import PathBank, finite_array

# Independently verified against Zenodo 4280526 archive members.
HASHES = {
    "DriverResponse_KEMAR_DV0001_1.sofa": "662f6c88aae9123554ec1a3a148618c838443e4daaef5897132b8a190347abc1",
    "DriverResponse_KEMAR_DV0001_2.sofa": "bbd5cd79e24960a3724764c1b2e7eddbb75951cd91f0603feeeff48cf7819ee8",
    "HRIR_KEMAR_DV0001_1.sofa": "91121986eb9a2eeae426d2a6e81a6c3675277bfd6b195724866a3689a7e0c6f9",
    "HRIR_KEMAR_DV0001_2.sofa": "0d643f126b4212cf15563ef85101c4a5610eada3ba5a788f8f5f255e9a2b77e5",
}


@dataclass(frozen=True)
class Scaling:
    """Chosen relative experiment units, not a calibrated Human profile."""
    pa_per_source_unit: float = .002
    volts_per_command: float = .1
    sample_per_pa: float = 100.

    def __post_init__(self):
        if not all(np.isfinite(v) and v > 0 for v in (
                self.pa_per_source_unit, self.volts_per_command, self.sample_per_pa)):
            raise ValueError("positive finite scaling required")


def path_arrays(hrir, driver, direction_indices, side, scaling=Scaling(), extra_delay=0):
    """Keep full 44 negative-time samples as common source delay;
    use full driver IR with 44 samples of explicitly added causalization
    latency plus one sample for strict causality and optional latency.
    No truncation, peak alignment or claims of minimum achievable delay.
    """
    h = finite_array(hrir, 3)
    g = finite_array(driver, 3)
    if h.shape != (87,10,356) or g.shape != (4,10,756):
        raise ValueError("unexpected Hearpiece axes")
    if side not in (0,1) or not isinstance(extra_delay,int) or extra_delay < 0:
        raise ValueError("side/delay")
    idx = np.asarray(direction_indices)
    if idx.ndim != 1 or not len(idx) or idx.dtype.kind not in "iu" or np.any((idx<0)|(idx>=87)):
        raise ValueError("direction indices")
    receivers = [6+side,8+side,2+side,side]
    p = h[idx][:,receivers,:].transpose(1,0,2)
    p *= scaling.pa_per_source_unit*scaling.sample_per_pa
    s = g[side,receivers,:]*scaling.volts_per_command*scaling.sample_per_pa
    s = np.pad(s, ((0,0),(1+extra_delay,0)))
    return PathBank(p,s,2,44100)


def read_pair(directory, repetition):
    import h5py
    if repetition not in (1,2):
        raise ValueError("only verified DV0001 insertions 1 and 2")
    arrays = []
    positions = None
    for prefix, shape in (("HRIR",(87,10,356)),("DriverResponse",(4,10,756))):
        name = f"{prefix}_KEMAR_DV0001_{repetition}.sofa"
        path = Path(directory)/name
        if hashlib.sha256(path.read_bytes()).hexdigest() != HASHES[name]:
            raise ValueError(f"unexpected SHA-256: {name}")
        with h5py.File(path,"r") as f:
            ir = finite_array(f["Data.IR"][()],3)
            if ir.shape != shape or not np.all(f["Data.Delay"][()]==44):
                raise ValueError("unexpected shape or negative-time convention")
            if not np.all(f["Data.SamplingRate"][()]==44100):
                raise ValueError("unexpected sample rate")
            if prefix == "HRIR":
                positions = finite_array(f["SourcePosition"][()],2)
                if positions.shape != (87,3):
                    raise ValueError("unexpected directions")
                names = f.attrs["ReceiverDescription"].decode().split()
                if names != ["Eardrum-L","Eardrum-R","InEar-L","InEar-R",
                             "Entrance-L","Entrance-R","OuterVent-L","OuterVent-R","Concha-L","Concha-R"]:
                    raise ValueError("receiver mapping")
            arrays.append(ir)
    return arrays[0], arrays[1], positions


def load_paths(directory, repetition, direction_indices, side, scaling=Scaling(), extra_delay=0):
    h,g,positions = read_pair(directory,repetition)
    bank = path_arrays(h,g,direction_indices,side,scaling,extra_delay)
    return bank, positions[np.asarray(direction_indices)].copy()

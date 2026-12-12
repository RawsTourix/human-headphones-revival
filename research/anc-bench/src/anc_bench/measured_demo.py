"""First conservative measured-path experiment with an approximate directional source.
No audio output. Exact model and reference insertion mismatch; no MEMS or optimized FB.
"""
import argparse
import hashlib
import json
import platform
from pathlib import Path
import time
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,welch
from .hearpiece import load_paths,Scaling,HASHES
from .simulation import Bench
from .controllers import ControlConfig
from .evaluation import attenuation_db


def band_power(x,fs,lo,hi):
    f,p=welch(x,fs=fs,nperseg=min(4096,len(x)),detrend=False)
    return float(np.sum(p[(f>=lo)&(f<hi)])*(f[1]-f[0]))


def ratio_db(a,b):
    return float(10*np.log10(a/b)) if min(a,b)>1e-20 else None


def run(directory, inputs, seconds=1.5):
    fs=44100
    n=int(seconds*fs)
    if not 1<=seconds<=30:
        raise ValueError("seconds 1..30")
    source_path=Path(inputs)/"etsi_train_2ch_30s_44100.wav"
    music_path=Path(inputs)/"music_2ch_30s_44100.wav"
    def read(path):
        rate,a=wavfile.read(path)
        if rate!=fs or a.shape[0]<n or a.ndim!=2 or not np.isfinite(a[:n]).all():
            raise ValueError("unexpected input")
        return a[:n,0].astype(float)
    # Already recorded binaural signal is only a proxy excitation, not free-field truth.
    q=sosfilt(butter(3,[60,500],btype="bandpass",fs=fs,output="sos"),read(source_path))
    q=q/np.sqrt(np.mean(q*q))
    q=q[:,None]
    m=read(music_path)*.03  # common gain, no per-mode normalization
    scale=Scaling()
    p1,pos=load_paths(directory,1,[0],0,scale)
    p2,_=load_paths(directory,2,[0],0,scale)
    model=p1.driver[:3]
    cases={}
    region=slice(n//2,None)
    for rep,plant in ((1,p1),(2,p2)):
        off=Bench(plant,ControlConfig(mode="off"),model).run(q,m)
        music=Bench(plant,ControlConfig(mode="off"),model).run(np.zeros_like(q),m)
        target=music.receivers[:,-1]
        baseline=off.receivers[:,-1]-target
        for mode in ("off","fxnlms"):
            start=time.perf_counter()
            a=off if mode=="off" else Bench(plant,ControlConfig(mode=mode,taps=128,mu=.03,
                           epsilon=1e-8,weight_limit=8.),model).run(q,m)
            residual=a.receivers[:,-1]-target
            p0=band_power(baseline[region],fs,60,500)
            p=band_power(residual[region],fs,60,500)
            cases[f"rep{rep}_{mode}"]={
                "band_60_500_db":ratio_db(p0,p),"total_db":attenuation_db(baseline[region],residual[region]),
                "band_off_power":p0,"band_on_power":p,"peak_command":float(abs(a.applied).max()),
                "weight_norm":float(np.linalg.norm(a.weights)),"clips":int(a.clipped.sum()),
                "fault":bool(a.fault[-1]),"runtime_seconds":time.perf_counter()-start}
    return dict(scope="conservative delayed measured reference, one left ear; not Human",
                python=platform.python_version(),numpy=np.__version__,
                rate=fs,samples=n,region=[n//2,n],directions=pos.tolist(),
                source="ETSI train L, bandpass 60-500 Hz, unit RMS; approximate directional excitation",
                source_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
                music_sha256=hashlib.sha256(music_path.read_bytes()).hexdigest(),
                music_gain=.03,scaling=scale.__dict__,
                driver_causalization_extra_samples=45,source_common_delay_samples=44,
                estimated_model="insertion 1 for all cases",sofa_sha256=HASHES,cases=cases)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sofa-dir",required=True)
    p.add_argument("--inputs",required=True)
    p.add_argument("--seconds",type=float,default=1.5)
    a=p.parse_args()
    print(json.dumps(run(a.sofa_dir,a.inputs,a.seconds),indent=2,allow_nan=False))


if __name__=="__main__":
    main()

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


def run(directory, inputs, seconds=1.5, sweep=False):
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
    # A predeclared coarse grid; select using insertion 1 only.
    candidates=[.0001,.0003,.001,.003,.01] if sweep else [.03]
    epsilon=1e-3 if sweep else 1e-8
    selected=None
    for rep,plant in ((1,p1),(2,p2)):
        start=time.perf_counter()
        off=Bench(plant,ControlConfig(mode="off"),model).run(q,m)
        off_runtime=time.perf_counter()-start
        music=Bench(plant,ControlConfig(mode="off"),model).run(np.zeros_like(q),m)
        target=music.receivers[:,-1]
        baseline=off.receivers[:,-1]-target
        p0=band_power(baseline[region],fs,60,500)
        def metrics(a,runtime,mu):
            residual=a.receivers[:,-1]-target
            p=band_power(residual[region],fs,60,500)
            first=np.flatnonzero(a.clipped)
            return {
                "mu":mu,"epsilon":epsilon if mu is not None else None,
                "band_60_500_db":ratio_db(p0,p),"total_db":attenuation_db(baseline[region],residual[region]),
                "band_off_power":p0,"band_on_power":p,"peak_command":float(abs(a.applied).max()),
                "weight_norm":float(np.linalg.norm(a.weights)),"clips":int(a.clipped.sum()),
                "first_clip_sample":int(first[0]) if len(first) else None,
                "fault":bool(a.fault[-1]),"runtime_seconds":runtime}
        cases[f"rep{rep}_off"]=metrics(off,off_runtime,None)
        if rep==2 and selected is None:
            continue
        for mu in candidates if rep==1 else [selected]:
            start=time.perf_counter()
            a=Bench(plant,ControlConfig(mode="fxnlms",taps=128,mu=mu,
                           epsilon=epsilon,weight_limit=8.),model).run(q,m)
            cases[f"rep{rep}_fxnlms_{mu:g}"]=metrics(a,time.perf_counter()-start,mu)
        if rep==1:
            valid=[x for k,x in cases.items() if k.startswith("rep1_fxnlms_")
                   and not x["fault"] and x["band_60_500_db"] is not None]
            if valid:
                selected=max(valid,key=lambda x:x["band_60_500_db"])["mu"]
            elif not sweep:
                # Reproduce initial fault on insertion 2 in baseline mode.
                selected=candidates[0]
    return dict(scope="conservative delayed measured reference, one left ear; not Human",
                python=platform.python_version(),numpy=np.__version__,
                rate=fs,samples=n,region=[n//2,n],directions=pos.tolist(),
                source="ETSI train L, bandpass 60-500 Hz, unit RMS; approximate directional excitation",
                source_sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),
                music_sha256=hashlib.sha256(music_path.read_bytes()).hexdigest(),
                music_gain=.03,scaling=scale.__dict__,
                driver_causalization_extra_samples=45,source_common_delay_samples=44,
                estimated_model="insertion 1 for all cases",sofa_sha256=HASHES,
                sweep=sweep,candidate_mu=candidates,selected_mu=selected,cases=cases)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sofa-dir",required=True)
    p.add_argument("--inputs",required=True)
    p.add_argument("--seconds",type=float,default=1.5)
    p.add_argument("--sweep",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.sofa_dir,a.inputs,a.seconds,a.sweep),indent=2,allow_nan=False))


if __name__=="__main__":
    main()

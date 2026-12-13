"""Training-only guard sweep and fixed FIR streaming check; offline."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from scipy.signal import lfilter,butter,sosfilt,welch
from scipy.io import wavfile
from .feasibility import (read_pair,make_plant,design,metrics,approximation,
                          Scaling,FS,TRAIN,TEST)
from .paths import PathBank
from .controllers import ControlConfig
from .simulation import Bench


def check(directory, inputs):
    h1,g1,pos=read_pair(directory,1)
    h2,g2,_=read_pair(directory,2)
    scale=Scaling()
    cases={}
    for side in (0,1):
        # 17 samples selected for better path fidelity, not max attenuation.
        p1,s1,_=make_plant(h1,g1,side,17)
        p2,s2,_=make_plant(h2,g2,side,17)
        trials=[]
        for penalty in (0.,.1,.5,2.,10.):
            w=design(p1,s1,TRAIN,256,ear_guard=penalty)
            train=metrics(p1,s1,w,TRAIN)
            trials.append((penalty,w,train))
            print("guard",side,penalty,train["eardrum_60_500"]["aggregate_db"],
                  train["eardrum_500_2000"]["worst_direction_db"],flush=True)
        eligible=[v for v in trials if v[2]["eardrum_500_2000"]["worst_direction_db"]>=-1.
                  and v[2]["eardrum_60_500"]["worst_direction_db"]>0.]
        row={"training":[{"penalty":v[0],"metrics":v[2]} for v in trials],"selected":None}
        if eligible:
            penalty,w,train=max(eligible,key=lambda v:v[2]["eardrum_60_500"]["aggregate_db"])
            row["selected"]=penalty
            row["horizontal1"]=metrics(p1,s1,w,TEST)
            row["horizontal2"]=metrics(p2,s2,w,np.arange(48))
            row["elevated2"]=metrics(p2,s2,w,np.arange(48,87))
            # Check actual causal simulation on insertion 2, two simultaneous
            # approximate recorded source waveforms, directions not used for fit.
            idx=[49,65]
            rec=[6+side,8+side,2+side,side]
            primary=h2[idx][:,rec,:].transpose(1,0,2)*scale.pa_per_source_unit*scale.sample_per_pa
            driver=np.stack([approximation(g2[side,j],17) for j in rec])*scale.volts_per_command*scale.sample_per_pa
            bank=PathBank(primary,driver,2,FS)
            model=driver[:3].copy() # exact leakage compensation for this check
            sources=[]
            hashes={}
            for name in ("etsi_train_2ch_30s_44100.wav","etsi_bus_2ch_30s_44100.wav"):
                path=Path(inputs)/name
                fs,a=wavfile.read(path)
                assert fs==FS and a.ndim==2
                a=sosfilt(butter(3,[60,2000],btype="bandpass",fs=FS,output="sos"),a[:FS,0].astype(float))
                a=a/np.sqrt(np.mean(a*a))
                sources.append(a)
                hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
            q=np.stack(sources,axis=1)
            off=Bench(bank,ControlConfig(mode="off"),model).run(q)
            on=Bench(bank,ControlConfig(mode="fixed",taps=256),model,w).run(q)
            # independent fixed convolution of uncontaminated reference verifies
            # streaming scheduler under exact leakage compensation.
            u=sum(lfilter(w[j],[1.],off.references[:,j]) for j in range(2))
            expected=off.receivers[:,-1]+lfilter(driver[-1],[1.],u)
            err=float(np.max(abs(on.receivers[:,-1]-expected)))
            def band(x,lo,hi):
                f,p=welch(x[FS//2:],fs=FS,nperseg=4096,detrend=False)
                return float(np.sum(p[(f>=lo)&(f<hi)]))
            row["streaming"]={"directions":pos[idx].tolist(),"samples":FS,
                "source_hashes":hashes,"max_waveform_difference":err,
                "clips":int(on.clipped.sum()),"fault":bool(on.fault[-1]),
                "peak_command":float(abs(on.applied).max()),
                "band_60_500_db":float(10*np.log10(band(off.receivers[:,-1],60,500)/band(on.receivers[:,-1],60,500))),
                "band_500_2000_db":float(10*np.log10(band(off.receivers[:,-1],500,2000)/band(on.receivers[:,-1],500,2000)))}
            if not on.fault[-1] and err>1e-9:
                raise AssertionError("fixed streaming mismatch")
        cases[str(side)]=row
        print("SELECTED",side,row["selected"],flush=True)
    return {"scope":"diagnostic guard penalty, not accepted controller; exact leakage compensation",
            "delay":17,"taps":256,"cases":cases}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sofa-dir",required=True);p.add_argument("--inputs",required=True);p.add_argument("--report",required=True)
    a=p.parse_args()
    if Path(a.report).exists():raise FileExistsError(a.report)
    result=check(a.sofa_dir,a.inputs)
    with open(a.report,"x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)


if __name__=="__main__":main()

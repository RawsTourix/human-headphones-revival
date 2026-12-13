"""Training-only noncausal diagnostic by frequency band and command cost."""
import argparse,json
from pathlib import Path
import numpy as np
from .feasibility import FS,FREQ,TRAIN,read_pair,make_plant
from .spectral import load_noise,spectrum,BANDS,db


def diagnose(directory,inputs):
    data,_=load_noise(inputs)
    psd=np.mean([spectrum(data[n][2*FS:12*FS,0]) for n in ("train","bus")],axis=0)
    h,g,_=read_pair(directory,1)
    out={}
    for side in (0,1):
        p,s,_=make_plant(h,g,side,17)
        x=p[TRAIN,:2,:]
        d=p[TRAIN,3,:]
        entries={}
        for lo,hi in BANDS[:3]:
            indices=np.flatnonzero((FREQ>=lo)&(FREQ<hi))
            rows=[]
            for effort in (0.,.05,.5,2.):
                a=b=command=0.;peak=0.
                for k in indices:
                    X=x[:,:,k];D=d[:,k];A=s[3,k]*X
                    if effort:
                        A=np.vstack([A,effort*X])
                        target=np.r_[-D,np.zeros(len(D))]
                    else:target=-D
                    W=np.linalg.lstsq(A,target,rcond=1e-12)[0]
                    U=X@W
                    E=D+s[3,k]*U
                    a+=psd[k]*float(np.vdot(D,D).real)
                    b+=psd[k]*float(np.vdot(E,E).real)
                    command+=psd[k]*float(np.vdot(U,U).real)
                    peak=max(peak,float(abs(U).max()))
                rows.append({"effort":effort,"oracle_db":db(a,b),
                             "command_rms_per_unit_source_band":float(np.sqrt(command/(psd[indices].sum()*len(TRAIN)))),
                             "max_command_transfer":peak})
            entries[f"{lo}_{hi}"]={"eardrum_secondary_gain_min":float(abs(s[3,indices]).min()),
                                  "eardrum_secondary_gain_max":float(abs(s[3,indices]).max()),"oracles":rows}
        out[str(side)]=entries
    return {"scope":"training-only unconstrained per-frequency complex least squares, not real-time controller",
            "rate":FS,"delay":17,"results":out}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sofa-dir",required=True);p.add_argument("--inputs",required=True);p.add_argument("--report",required=True)
    a=p.parse_args()
    if Path(a.report).exists():raise FileExistsError(a.report)
    result=diagnose(a.sofa_dir,a.inputs)
    with open(a.report,"x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result),flush=True)


if __name__=="__main__":main()

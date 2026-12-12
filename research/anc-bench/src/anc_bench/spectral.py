"""Noise-weighted fixed causal ANC design, with held-out recorded proxy scenes.

No physical I/O. Eardrum transfer is available for offline design only.
Independent sources in the design ensemble; validation includes actual
cross terms through simultaneous time-domain convolution.
"""
import argparse,hashlib,json,platform
from pathlib import Path
import numpy as np
import scipy
from scipy.linalg import solve
from scipy.signal import butter,sosfilt,welch,csd,lfilter,fftconvolve
from scipy.io import wavfile
from .feasibility import (FS,NFFT,FREQ,OMEGA,TRAIN,TEST,basis,response,
                          design,make_plant,approximation,read_pair,Scaling,HASHES)

BANDS=((60,100),(100,250),(250,500),(60,500),(500,2000),(2000,20000))
NAMES=("train","bus","aircraft")


def band_power(p,lo,hi):
    b=(FREQ>=lo)&(FREQ<hi)
    return float(np.sum(p[b])*(FS/NFFT))


def db(off,on):
    return float(10*np.log10(off/on)) if min(off,on)>1e-20 else None


def spectrum(a):
    return welch(a,fs=FS,nperseg=NFFT,noverlap=NFFT//2,detrend=False,axis=0)[1]


def cross_spectrum(a):
    """S_ij=E[X_i conj(X_j)], scipy.csd conjugates its first argument."""
    a=np.asarray(a,float)
    if a.ndim!=2 or len(a)<NFFT:
        raise ValueError("samples x channels, at least one FFT window")
    n=a.shape[1]
    out=np.empty((len(FREQ),n,n),complex)
    for i in range(n):
        for j in range(i,n):
            _,v=csd(a[:,j],a[:,i],fs=FS,nperseg=NFFT,noverlap=NFFT//2,detrend=False)
            out[:,i,j]=v
            out[:,j,i]=v.conj()
    return out


def propagated_power(transfer,cov):
    """H S H^H for complex rows of transfer functions."""
    return np.maximum(np.einsum("fi,fij,fj->f",transfer,cov,transfer.conj()).real,0.)


def load_noise(directory):
    data={};stats={}
    sos=butter(3,[60,2000],btype="bandpass",fs=FS,output="sos")
    for name in NAMES:
        path=Path(directory)/f"etsi_{name}_2ch_30s_44100.wav"
        rate,a=wavfile.read(path)
        if rate!=FS or a.ndim!=2 or a.shape[1]!=2 or len(a)<25*FS:
            raise ValueError(str(path))
        a=sosfilt(sos,a.astype(float),axis=0)
        # Separate source level assumption, not independent mic normalization.
        # Aircraft uses its own held-out prefix only for level reference,
        # never for controller fitting.
        rms=float(np.sqrt(np.mean(a[2*FS:12*FS,0]**2)))
        a=a/rms
        data[name]=a
        # Never inspect aircraft or holdout PSD during fitting.
        p=spectrum(a[2*FS:12*FS,0])
        mat=cross_spectrum(a[2*FS:12*FS])
        c=abs(mat[:,0,1])**2/np.maximum((mat[:,0,0]*mat[:,1,1]).real,1e-300)
        stats[name]={"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"normalization_rms":rms,
                    "band_fraction":{f"{lo}_{hi}":band_power(p,lo,hi)/band_power(p,60,2000) for lo,hi in BANDS},
                    "peak_frequency":float(FREQ[np.argmax(p)]),
                    "median_lr_coherence_60_500":float(np.median(c[(FREQ>=60)&(FREQ<500)]))}
    return data,stats


def weighted_design(p,s,psd,taps=256,guard=2.,ridge=.00001):
    """Regularized real FIR. Fit target eardrum and internal residual.
    PSD-weighted target, flat outside-band guard, command penalty.
    Guard is soft, not a proven worst-case constraint.
    """
    if np.shape(psd)!=(len(FREQ),) or np.any(psd<0) or not np.all(np.isfinite(psd)):
        raise ValueError("PSD")
    band=(FREQ>=60)&(FREQ<500)
    # Normalize the training PSD within the target band, use a 5% flat floor.
    norm=np.mean(psd[band])
    if norm<=0:
        raise ValueError("silent target band")
    shape=.95*psd/norm+.05
    use=(FREQ<=2000)|(np.arange(len(FREQ))%8==0)
    f=FREQ[use];quad=np.where(f>2000,8.,1.)
    w=np.where((f>=60)&(f<500),shape[use],0.)
    outside=np.where((f>=500)&(f<=2000),1.,.02)
    outside=np.where(f>=500,outside,0.)
    x=p[TRAIN,:2,:][:,:,use].transpose(2,0,1)
    b=basis(taps,OMEGA[use])
    xmat=(x[:,:,:,None]*b[:,None,None,:]).reshape(len(f),len(TRAIN),2*taps)
    normal=np.zeros((2*taps,2*taps));rhs=np.zeros(2*taps)
    def accumulate(sec,target,weight):
        a=(xmat*sec[:,None,None]*np.sqrt(weight*quad)[:,None,None]).reshape(-1,2*taps)
        y=(-target*np.sqrt(weight*quad)[:,None]).ravel()
        normal[:]+=(a.conj().T@a).real
        rhs[:]+=(a.conj().T@y).real
    accumulate(s[3,use],p[TRAIN,3,:][:,use].T,w+guard*outside)
    accumulate(s[2,use],p[TRAIN,2,:][:,use].T,.2*w+.1*guard*outside)
    accumulate(np.full(len(f),.05),np.zeros((len(f),len(TRAIN))),w+.1+guard*outside)
    normal.flat[::len(normal)+1]+=ridge*np.mean(normal.diagonal())
    return solve(normal,rhs,assume_a="pos").reshape(2,taps)


def ensemble(p,s,w,indices,psd):
    u=np.einsum("qrf,rf->qf",p[indices,:2,:],response(w))
    out={}
    for lo,hi in BANDS:
        b=(FREQ>=lo)&(FREQ<hi)
        d=p[indices,3,:][:,b]
        e=d+u[:,b]*s[3,b]
        weight=psd[b] if hi<=500 else np.ones(b.sum())
        a=np.sum(abs(d)**2*weight,axis=1);z=np.sum(abs(e)**2*weight,axis=1)
        v=10*np.log10(a/np.maximum(z,1e-300))
        out[f"{lo}_{hi}"]={"aggregate_db":db(float(a.sum()),float(z.sum())),"worst_db":float(v.min())}
    return out


def fixed_run(primary,actual,estimated,w,q):
    """Exact linear recurrence for frozen FIR and imperfect leakage model.
    u=W*x0+W*(F-Fhat)*u. Zero initial state; no future inputs.
    Reject unbounded/nonfinite and report conservative small-gain L1.
    """
    y=np.stack([sum(fftconvolve(q[:,i],h,mode="full")[:len(q)]
                    for i,h in enumerate(row)) for row in primary],axis=1)
    u0=sum(lfilter(w[i],[1.],y[:,i]) for i in range(2))
    delta=actual[:2]-estimated[:2]
    loop=sum(np.convolve(w[i],delta[i]) for i in range(2))
    if abs(loop[0])>1e-14:
        raise ValueError("algebraic loop")
    den=-loop;den[0]+=1.
    bound=float(np.sum(abs(loop)))
    u=lfilter([1.],den,u0)
    if not np.all(np.isfinite(u)) or abs(u).max()>1.:
        return y,None,u,bound
    out=y+np.stack([lfilter(g,[1.],u) for g in actual],axis=1)
    return y,out,u,bound


def validate(h,g,gmodel,side,w,idx,q):
    scale=Scaling();rec=[6+side,8+side,2+side,side]
    primary=h[idx][:,rec,:].transpose(1,0,2)*scale.pa_per_source_unit*scale.sample_per_pa
    actual=np.stack([approximation(g[side,j],17) for j in rec])*scale.volts_per_command*scale.sample_per_pa
    estimated=np.stack([approximation(gmodel[side,j],17) for j in rec])*scale.volts_per_command*scale.sample_per_pa
    off,on,u,bound=fixed_run(primary,actual,estimated,w,q)
    row={"loop_l1_bound":bound,"peak_command":float(abs(u).max()) if np.isfinite(u).all() else None,
         "valid":on is not None,"band_db":{}}
    if on is None:return row
    a=spectrum(off[FS//2:,-1]);b=spectrum(on[FS//2:,-1])
    row["band_db"]={f"{lo}_{hi}":db(band_power(a,lo,hi),band_power(b,lo,hi)) for lo,hi in BANDS}
    # Independent spectral prediction including actual cross terms.
    cov=cross_spectrum(q[FS//2:])
    p=response(primary).transpose(2,0,1)
    s=response(actual)
    delta=response(actual[:2]-estimated[:2])
    W=response(w)
    loop=np.sum(W*delta,axis=0)
    U=np.einsum("rf,frq->fq",W,p[:,:2,:])/(1-loop[:,None])
    H=p[:,-1,:]+s[-1,:,None]*U
    pa=propagated_power(p[:,-1,:],cov)
    pb=propagated_power(H,cov)
    row["csd_prediction_60_500_db"]=db(band_power(pa,60,500),band_power(pb,60,500))
    return row


def run(directory,inputs):
    data,stats=load_noise(inputs)
    psd=np.mean([spectrum(data[n][2*FS:12*FS,0]) for n in ("train","bus")],axis=0)
    h1,g1,pos=read_pair(directory,1);h2,g2,_=read_pair(directory,2)
    result={}
    # Fixed, predeclared disjoint test windows; all fitting on 2-12 s and TRAIN.
    scenes=[("train_bus_heldout",[49,65],np.stack([data[n][15*FS:19*FS,0] for n in ("train","bus")],axis=1)),
            ("aircraft_heldout",[83],data["aircraft"][15*FS:19*FS,0,None]),
            ("train_bus_other_heldout",[5,29],np.stack([data[n][21*FS:25*FS,0] for n in ("bus","train")],axis=1))]
    for side in (0,1):
        p1,s1,_=make_plant(h1,g1,side,17)
        p2,s2,_=make_plant(h2,g2,side,17)
        base=design(p1,s1,TRAIN,256,ear_guard=2.)
        trials=[]
        for guard in (.1,.5,2.,8.):
            for ridge in (1e-5,1e-3):
                w=weighted_design(p1,s1,psd,256,guard,ridge)
                m=ensemble(p1,s1,w,TRAIN,psd)
                trials.append((guard,ridge,w,m))
                print("TRAIN",side,guard,ridge,m["60_500"]["aggregate_db"],m["500_2000"]["worst_db"],flush=True)
        eligible=[v for v in trials if v[3]["500_2000"]["worst_db"]>=-1. and v[3]["60_500"]["worst_db"]>0.]
        row={"train_trials":[{"guard":v[0],"ridge":v[1],"metrics":v[3]} for v in trials],"selected":None}
        candidates={"flat_baseline":base}
        if eligible:
            guard,ridge,w,_=max(eligible,key=lambda v:v[3]["60_500"]["aggregate_db"])
            candidates["spectral"]=w;row["selected"]={"guard":guard,"ridge":ridge}
        row["evaluation"]={}
        for name,w in candidates.items():
            v={"horizontal_fit2":ensemble(p2,s2,w,np.arange(48),psd),"scenes":{}}
            for scene,idx,q in scenes:
                v["scenes"][scene]=validate(h2,g2,g1,side,w,idx,q)
                print("VALIDATION",side,name,scene,json.dumps(v["scenes"][scene]),flush=True)
            row["evaluation"][name]=v
        result[str(side)]=row
    return {"scope":"offline proxy source scenes, separate ears, no music; not Human",
            "python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
            "rate":FS,"nfft":NFFT,"delay":17,"taps":256,"training":[2,12],"test_windows":[[15,19],[21,25]],
            "train_indices":TRAIN.tolist(),"sofa_sha256":HASHES,"source_stats":stats,"results":result}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sofa-dir",required=True);p.add_argument("--inputs",required=True);p.add_argument("--report",required=True)
    a=p.parse_args()
    if Path(a.report).exists():raise FileExistsError(a.report)
    result=run(a.sofa_dir,a.inputs)
    with open(a.report,"x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)


if __name__=="__main__":main()

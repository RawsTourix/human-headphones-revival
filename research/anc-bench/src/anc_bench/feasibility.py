"""Frequency-domain causal FIR design and noncausal reference bound.

Linear, exact leakage subtraction, single actuator; independent equal-power
direction ensemble, no music or electronic calibration. Offline only.
"""
import argparse
import json
import platform
from pathlib import Path
import numpy as np
import scipy
from scipy.linalg import solve
from .hearpiece import read_pair, Scaling, HASHES

FS = 44100
NFFT = 8192
TRAIN = np.arange(0, 48, 6)
TEST = np.setdiff1d(np.arange(48), TRAIN)
FREQ = np.fft.rfftfreq(NFFT, 1/FS)
OMEGA = 2*np.pi*FREQ/FS


def response(a):
    return np.fft.rfft(a, n=NFFT, axis=-1)


def real_ridge(a, b, ridge):
    """Real coefficients, complex sampled least squares."""
    a = np.asarray(a)
    b = np.asarray(b)
    if ridge <= 0:
        raise ValueError("positive ridge")
    normal = (a.conj().T @ a).real
    rhs = (a.conj().T @ b).real
    normal.flat[::normal.shape[0]+1] += ridge
    return solve(normal, rhs, assume_a="pos")


def basis(taps, omega=OMEGA):
    return np.exp(-1j*omega[:,None]*np.arange(taps))


def db_ratio(off, on):
    if off <= 0 or on <= 0:
        return None
    return float(10*np.log10(off/on))


def approximation(raw, delay, correction_taps=96):
    """Approximate physical t=0 using common delay D, causal taps >=1.
    Retain all available causal tail and fit only early correction taps.
    Penalize broadband relative error and especially ANC band error.
    This is an approximation, not identified physical electronics.
    """
    if not 1 <= delay <= 45:
        raise ValueError("delay 1..45")
    raw = np.asarray(raw,float)
    target = response(raw)*np.exp(1j*OMEGA*(44-delay))
    start = 44-delay
    if start < 0:
        h = np.pad(raw,(-start,0))
    else:
        h = raw[start:].copy()
    h[0]=0.
    if delay == 45:
        return h
    residual = target-response(h)
    scale = np.maximum(abs(target),.002*np.max(abs(target)))
    weight = np.where((FREQ>=60)&(FREQ<=2000),1.,.02)/scale
    b = basis(correction_taps+1)[:,1:]
    a = b*weight[:,None]
    ridge = 1e-4*float(np.mean(np.sum(abs(a)**2,axis=0)))
    h[1:correction_taps+1] += real_ridge(a,residual*weight,ridge)
    return h


def path_error(raw, h, delay):
    target = response(raw)*np.exp(1j*OMEGA*(44-delay))
    actual = response(h)
    out={}
    for lo,hi in ((60,500),(60,2000)):
        b=(FREQ>=lo)&(FREQ<=hi)
        ratio=actual[b]/target[b]
        out[f"{lo}_{hi}"]={
            "max_db":float(np.max(abs(20*np.log10(np.maximum(abs(ratio),1e-300))))),
            "max_deg":float(np.max(abs(np.angle(ratio,deg=True)))),
            "relative_complex_rms":float(np.linalg.norm(actual[b]-target[b])/np.linalg.norm(target[b]))}
    return out


def make_plant(hrir, driver, side, delay):
    receivers=[6+side,8+side,2+side,side]
    scale=Scaling()
    # primary common 44-sample shift cancels in same-source transfer ratios
    p=response(hrir[:,receivers,:])*scale.pa_per_source_unit*scale.sample_per_pa
    raw=driver[side,receivers,:]
    fits=[approximation(g,delay) for g in raw]
    s=np.stack([response(h) for h in fits])*scale.volts_per_command*scale.sample_per_pa
    errors=[path_error(g,h,delay) for g,h in zip(raw,fits)]
    return p,s,errors


def design(p,s,indices,taps=128,regularization=.001,ear_guard=0.):
    """Minimize internal error (not eardrum truth) + command + weight norm.
    Flat equal source PSD within bands. Fit only selected directions.
    """
    freq_weight=np.where((FREQ>=60)&(FREQ<=500),1.,
                         np.where((FREQ>500)&(FREQ<=2000),.10,.005))
    # Use every fourth bin outside 2k, with quadrature correction.
    use=(FREQ<=2000)|(np.arange(len(FREQ))%4==0)
    f=FREQ[use]
    weight=np.sqrt(freq_weight[use]*np.where(f>2000,4.,1.))
    x=p[indices,:2,:][:,:,use].transpose(2,0,1) # freq,direction,ref
    d=p[indices,2,:][:,use].T
    sec=s[2,use]
    b=basis(taps,OMEGA[use])
    xmat=(x[:,:,:,None]*b[:,None,None,:]).reshape(len(f),len(indices),2*taps)
    a=(xmat*sec[:,None,None]*weight[:,None,None]).reshape(-1,2*taps)
    target=(-d*weight[:,None]).ravel()
    # Command RMS penalty, absolute normalized units; scale explicitly.
    command=(xmat*(.05*weight[:,None,None])).reshape(-1,2*taps)
    a=np.concatenate([a,command],axis=0)
    target=np.r_[target,np.zeros(len(command),complex)]
    if ear_guard > 0:
        # Additional training-only eardrum residual penalty outside ANC band.
        guard = np.sqrt(ear_guard*np.where(f>2000,.02,1.))* (f>=500)
        guard_a=(xmat*s[3,use][:,None,None]*guard[:,None,None]).reshape(-1,2*taps)
        guard_b=(-p[indices,3,:][:,use].T*guard[:,None]).ravel()
        a=np.concatenate([a,guard_a],axis=0)
        target=np.r_[target,guard_b]
    ridge=regularization*float(np.mean(np.sum(abs(a)**2,axis=0)))
    return real_ridge(a,target,ridge).reshape(2,taps)


def metrics(p,s,w,indices):
    x=p[indices,:2,:]
    u=np.einsum("qrf,rf->qf",x,response(w))
    out={}
    for name,j in (("error",2),("eardrum",3)):
        d=p[indices,j,:]
        e=d+u*s[j]
        for lo,hi in ((60,500),(500,2000)):
            b=(FREQ>=lo)&(FREQ<hi)
            off=np.sum(abs(d[:,b])**2,axis=1)
            on=np.sum(abs(e[:,b])**2,axis=1)
            vals=10*np.log10(off/np.maximum(on,1e-300))
            out[f"{name}_{lo}_{hi}"]={
                "aggregate_db":db_ratio(float(off.sum()),float(on.sum())),
                "worst_direction_db":float(vals.min()),
                "median_direction_db":float(np.median(vals))}
    out["max_command_transfer"]=float(abs(u).max())
    out["weight_norm"]=float(np.linalg.norm(w))
    return out


def oracle(p,s,indices):
    """Unconstrained complex coefficients per frequency; target-specific
    optimum for the same ensemble, no causality/command/noise constraints.
    """
    b=np.flatnonzero((FREQ>=60)&(FREQ<=500))
    x=p[indices,:2,:]
    out={}
    for name,j in (("error",2),("eardrum",3)):
        off=on=0.
        for k in b:
            a=x[:,:,k]*s[j,k]
            d=p[indices,j,k]
            w=np.linalg.lstsq(a,-d,rcond=1e-12)[0]
            off+=float(np.vdot(d,d).real)
            e=d+a@w
            on+=float(np.vdot(e,e).real)
        out[name]=db_ratio(off,on)
    return out


def run(directory):
    h1,g1,pos1=read_pair(directory,1)
    h2,g2,pos2=read_pair(directory,2)
    if not np.array_equal(pos1,pos2) or not np.allclose(pos1[:48,1],0):
        raise ValueError("direction mapping")
    result={}
    # Same two microphones; fit on insertion 1 eight directions, evaluate
    # remaining 40 directions, and all 48 directions on insertion 2.
    for side in (0,1):
        for delay in (1,9,17,45):
            p1,s1,e1=make_plant(h1,g1,side,delay)
            p2,s2,e2=make_plant(h2,g2,side,delay)
            for taps in (64,128,256):
                w=design(p1,s1,TRAIN,taps)
                key=f"side{side}_delay{delay}_taps{taps}"
                row=dict(train=metrics(p1,s1,w,TRAIN),
                         unseen_direction=metrics(p1,s1,w,TEST),
                         unseen_insertion=metrics(p2,s2,w,np.arange(48)),
                         path_errors=[e1,e2],
                         oracle=oracle(p1,s1,TRAIN) if taps==64 else None)
                result[key]=row
                print(key, "train/test/fit2",*[round(row[k]["eardrum_60_500"]["aggregate_db"],3) for k in
                        ("train","unseen_direction","unseen_insertion")],flush=True)
    return dict(scope="linear frequency-domain reference analysis; exact leakage subtraction, no music",
                python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                fs=FS,nfft=NFFT,train_indices=TRAIN.tolist(),test_indices=TEST.tolist(),
                delay_samples=[1,9,17,45],taps=[64,128,256],sofa_sha256=HASHES,
                configurations=result)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sofa-dir",required=True)
    p.add_argument("--report",required=True)
    a=p.parse_args()
    report=Path(a.report)
    if report.exists():
        raise FileExistsError(report)
    result=run(a.sofa_dir)
    with report.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)


if __name__=="__main__":
    main()

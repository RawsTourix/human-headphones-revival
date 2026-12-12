"""Reproducible toy experiment; no measured-data or physical claims."""
import argparse
import json
import platform
import numpy as np
from .paths import PathBank
from .controllers import ControlConfig
from .simulation import Bench
from .evaluation import attenuation_db


def toy():
    p = np.zeros((4,2,8))
    p[0,0,0],p[1,1,0] = 1.,1.
    p[2,0,4],p[2,1,5] = .7,.45
    p[3] = p[2]
    g = np.zeros((4,3))
    g[0,2],g[1,2],g[2,2],g[3,2] = .1,-.06,.8,.8
    return PathBank(p,g,2)


def experiment(samples=12000, seed=1528):
    if samples < 4000:
        raise ValueError("at least 4000 samples")
    paths = toy()
    rng = np.random.default_rng(seed)
    q = rng.uniform(-.2,.2,(samples,2))
    model = paths.driver[:3].copy()
    results = {}
    baseline = Bench(paths,ControlConfig(mode="off"),model).run(q)
    region = slice(samples//2,None)
    for name in ("off","fxlms","fxnlms","feedback","hybrid"):
        gain = .15 if name in {"feedback","hybrid"} else 0.
        mu = .5 if name == "fxlms" else .06
        run = Bench(paths,ControlConfig(mode=name,taps=12,mu=mu,
                    feedback_gain=gain),model).run(q)
        off_power = float(np.mean(baseline.receivers[region,-1]**2))
        on_power = float(np.mean(run.receivers[region,-1]**2))
        floor = 1e-20
        lower_bound = (float(10*np.log10(off_power/floor))
                       if off_power > floor and on_power <= floor else None)
        results[name] = dict(
            error_db=attenuation_db(baseline.error[region],run.error[region]),
            eardrum_db=attenuation_db(baseline.receivers[region,-1],run.receivers[region,-1]),
            eardrum_off_power=off_power,eardrum_on_power=on_power,
            eardrum_db_lower_bound=lower_bound,metric_floor=floor,
            peak=float(np.max(np.abs(run.applied))),clips=int(run.clipped.sum()),
            fault=bool(run.fault[-1]))
    return dict(scope="synthetic exactly matched normalized plant, no Human claims",
                seed=seed,samples=samples,rate=paths.sample_rate,
                evaluated_samples=samples-samples//2,python=platform.python_version(),
                numpy=np.__version__,results=results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples",type=int,default=12000)
    parser.add_argument("--seed",type=int,default=1528)
    args=parser.parse_args()
    print(json.dumps(experiment(args.samples,args.seed),indent=2,allow_nan=False))


if __name__=="__main__":
    main()

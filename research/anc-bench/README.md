# ANC Research Bench — synthetic core 0.1.0

Independent offline research, **not Human firmware or a digital twin**. Normalized effective digital paths only; no physical audio output, BLE, device transport, or measured Hearpiece data yet.

From this directory, with NumPy installed, run PowerShell:

```powershell
$env:PYTHONPATH = "$PWD/src"
python -m unittest discover -s tests -v
python -m anc_bench.demo
```

Linux/macOS: `PYTHONPATH=src python -m unittest discover -s tests -v` and `PYTHONPATH=src python -m anc_bench.demo`.

Implemented: single actuator, two or more reference channels, one error and separate evaluation receiver, causal FIR primary/driver paths, independent estimated driver model, stateful FxLMS/FxNLMS, fixed FIR baseline, provisional constant-gain feedback and hybrid with exact nominal filtered-reference recursion. Music prediction and reference leakage compensation use modeled paths and past commands. Clipping latches fault and disables ANC on subsequent samples; nonfinite values abort offline. The feedback gain is not optimized SOS-IIR; model-stability check is nominal scalar only. No robustness or physical safety guarantee. Toy evaluation and error paths are deliberately identical; measured paths must be separate. Demo uses exact matched models, no absolute SPL, no extrapolation to real performance. No private data required.

Next: independent SOFA revision/timing/units audit, calibrated/relative scene model, reference MEMS responses, measured closed-loop tests, robust SOS feedback and stereo/MIMO. See docs/07-dsp-and-anc/anc-bench-design.md.

## Measured reference adapter (optional)

Install the measured extras in a suitable isolated environment or use existing SciPy/h5py. Use the same PYTHONPATH as above. Example PowerShell (private local archive; no audio output):

```powershell
python -m anc_bench.measured_demo --sofa-dir C:\Human-Headphones-Research\original\acoustic\hearpiece --inputs C:\Human-Headphones-Research\workspace\acoustic-inputs --seconds 1.5 --sweep
```

The adapter accepts only the four verified DV0001 V3 files by SHA-256, keeps full measured IRs, maps left/right independently, and uses explicit relative scaling and added delay. This conservative causalization adds 45 samples to the driver time axis relative to documented nominal zero. It is not a low-latency physical reconstruction. The demo runs only the left side; other side is supported by the loader and synthetic mapping tests. Train-L excitation is an approximate directional proxy, not recovered pressure field. Best nonfault trial did not improve target-band noise on insertion 1; do not call selected mu an accepted setting. See docs for results. The preceding synthetic-only description is the scope of the first core; measured support is limited to this extension.

## Frequency-domain feasibility and fixed streaming diagnostic

With optional measured dependencies and PYTHONPATH as above:

```powershell
python -m anc_bench.feasibility --sofa-dir <private-sofa-dir> --report <new-local-report.json>
python -m anc_bench.guard_demo --sofa-dir <private-sofa-dir> --inputs <private-input-dir> --report <new-local-report.json>
```

First command fits regularized real causal FIRs for flat source spectra, compares delay approximations and target-specific noncausal oracle. Second applies training-only guard penalty and validates fixed streaming against independent convolution using two recorded proxy sources. These are diagnostics, not an accepted controller. See docs/07-dsp-and-anc/causal-feasibility.md. No audio playback.

## Noise-weighted synthesis and low-frequency diagnosis

```powershell
python -m anc_bench.spectral --sofa-dir <private-sofa-dir> --inputs <private-input-dir> --report <new-local-report.json>
python -m anc_bench.low_frequency --sofa-dir <private-sofa-dir> --inputs <private-input-dir> --report <new-local-report.json>
```

The spectral module compares PSD-weighted FIR and previous baseline, with source CSD and causal fixed leakage recurrence checks. The low-frequency module computes training-only noncausal command-effort tradeoff. No accepted controller; see docs/07-dsp-and-anc/spectral-design.md.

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

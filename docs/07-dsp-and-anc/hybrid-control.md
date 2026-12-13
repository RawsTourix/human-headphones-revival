# Hybrid ANC — mathematical model and controller candidates

2026-12-12. HYPOTHESIS: multi-reference FxNLMS feedforward + robust fixed SOS-IIR feedback is initial candidate, not proven superior. Compare against alternatives on identical causal plants. S44 supports multi-reference hybrid/subband as a research direction, not our exact controller; S45/S46 motivate robust SOS optimization. No performance measurements yet.

## Signal model

All convolution paths include explicitly declared time and units. Let q[k] be external source pressure at a defined reference point (Pa), v[k] actual driver terminal voltage (V), m[k] known music command, u[k] controller command. For receiver j and source i, with causal sampled convolution:

p_j = sum_i H_ji * q_i + sum_a G_ja * v_a
x_j = M_j(p_j) + sensor noise
v = A(m + u_ff + u_fb)

H: source→receiver (dimensionless transfer if referenced to Pa); G: voltage→receiver Pa/V. M: microphone response and gain into digital units; A: DAC/amp and limits. Decompose driver-to-reference leakage F, secondary path S to error sensors, and path E to eardrums, including cross-ear terms when supported. Use actual applied voltage/command after limit for compensation. For ideal linear case use effective digitized paths and common units.

Do not convolve ETSI L/R as if they were already Hearpiece outer microphones. For first directional scene use a selected recorded channel as approximate source waveform, calibrated by explicitly chosen scale (not source SPL recovery). Generate all receiver signals from same source and matched H bank. Multiple sources need declared directions and correlation; no claim of reconstructed diffuse field. DEMAND raw 16ch is separately useful for coherence/reference selection and regression, not matched internal pressure. S47 provides a related published augmentation method; S48 supplies independent ANC path dataset.

## Timing and calibration gate

S41 Data.Delay=44 denotes negative-time support. Interpret sample index relative to documented common time origin, not another +44 sample electronic delay. Verify version of mirror, relative phase, polarity, onset/energy and common delay handling. For negative support quantify energy; select physically justified common time reference or documented approximation (with sensitivity analysis), not independent peak shifts or discarding meaningful acausal content silently. HRIR and DriverResponse have different units/normalization; scale source pressure and DAC voltage separately. Microphone response compensation in published data must be reviewed before adding M. Frequencies below 60 Hz in HRIR extrapolated: report separately, not validated sub-bass performance. Do not optimize a controller on an unresolved timing convention.

## Music compensation and signs

Use positive acoustic superposition convention. Define effective error path S (digital controller command → digital error microphone), feedback C with u_fb=-C*e, feedforward u_ff=sum_i w_i^T X_i. At error microphone y = d + S*(m+u_ff+u_fb); define e=y-S_hat*m (after consistent timing and linear output units). Under perfect music model and no saturation, e=d+S*(u_ff+u_fb). Internal MIC target is residual noise, not zero total sound with music. Evaluate music at eardrum against music-only ANC-off on same plant. For nonlinear saturation, exact separation is not generally possible; log it, freeze adaptation as appropriate and evaluate paired runs. Music leakage to external refs must also be handled (model-based subtraction or controlled reference selection); monitor residual correlation. Do not give controller the true simulated d or hidden source q.

If reference leakage and cross-ear coupling neglected, frozen scalar feedback loop has sensitivity L=1/(1+S*C), effective secondary path S_eff=L*S. Use S_eff (or validated measured closed-loop derivative) for feedforward adaptation; using open-loop S blindly is incorrect. If reference leakage is present and raw x includes controller output, this expression is insufficient. For frozen W, x=x0+F*u, e=d+S*u, u=W*x-C*e, giving (I-WF+CS)u=W*x0-C*d with compatible dimensions. Verify full return difference, internal stability and robustness; use validated leakage compensation or evaluate full derivative. Do not claim global adaptive stability from frozen linear stability.

## Adaptive feedforward

For R references and N FIR coefficients each, X_i[k]=[x_i[k],...,x_i[k-N+1]], Xf_i built from causal filtered reference S_eff_hat*x_i. For one actuator and one error, negative gradient with chosen positive sign convention:

```text
u_ff[k] = sum_i dot(w_i[k], X_i[k])
w_i[k+1] = (1-lambda)*w_i[k]
           - mu * e[k]*Xf_i[k] / (epsilon + sum_j dot(Xf_j[k], Xf_j[k]))
```

FxLMS baseline omits normalization (step units differ). Normalization uses total filtered-reference energy, not independent per-channel arbitrary scaling. Use epsilon in appropriate squared digital units; leakage lambda and step mu are experimental. Initialize zero weights; keep bounded control output and coefficients; freeze on clipping, faults, tiny reference power or invalid model. FxNLMS normalization is not a universal convergence/stability proof. For multi-actuator/multi-error extension use gradient sum over error channels with corresponding secondary paths; do not apply single-channel formula unchanged. Compare fixed FIR, FxLMS, FxNLMS, feedback-only and hybrid; later subband/variable step alternatives only if evidence warrants.

## Robust feedback controller

C is a causal stable cascade of SOS biquads, with explicit sign and delay. Fit on insertion 1, validate on insertion 2 before any refit. Optimize band-weighted residual at error mic and eardrum separately, constraint on outside-band amplification, command energy, pole radius, gain/phase or disk margins and peak sensitivity across scenario uncertainty. Check internal closed-loop poles with full return paths and frequency response; stable biquads alone do not guarantee stable closed loop. With measured FIR, compute closed-loop characteristic consistently with delay and sign; Nyquist/frequency grid plus pole/internal-state checks, not only a coarse magnitude grid. For nonlinear or time-varying adaptation use stress tests and runtime checks as additional evidence. Include C=0 as baseline; reject any candidate failing criteria. Design for low-frequency band first, not inverse of a nonminimum-phase secondary path. No real-world controller coefficients or guaranteed dB targets yet.

## Implementation order

Synthetic path and known fixed FIR → FxLMS gradient finite-difference check → FxNLMS and two references → measured paths → stable feedback-only → hybrid with effective secondary path → music compensation and leakage → perturbation/MIMO. Keep a deterministic baseline and freeze configuration before held-out tests. See [experiment protocol](anc-experiments.md).

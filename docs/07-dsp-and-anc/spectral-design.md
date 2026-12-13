# Noise-weighted ANC: PSD, CSD, fixed FIR and low-frequency diagnosis

2026-12-12. CONFIRMED computational results on Hearpiece V3 DV0001 only. No Human measurements or accepted controller.

## Data separation and objective

Three prepared ETSI binaural recordings are used as **proxy source excitations**, not as a reconstructed sound field. Apply causal third-order Butterworth bandpass 60–2000 Hz to both channels, scale each recording by its L-channel RMS in 2–12 s, preserving L/R relative gain. Training PSD uses only train L and bus L, 2–12 s. Aircraft statistics and its level reference are descriptive, not used in design/selection. Test intervals 15–19 and 21–25 s; ignore initial 0.5 s in validation metrics. Separate ears, no music, no cross-ear coupling. Hearpiece insertion 1, eight horizontal directions for training; insertion 2 for evaluation. These are different segments of the same transport recordings, not entirely independent recordings; aircraft is an additional recording not used in fitting. Some directions/insertions were studied earlier.

Welch FFT8192, 50% overlap, no detrend, 44.1 kHz. S_ij=E[X_i conj(X_j)], scipy.csd(j,i) convention. For linear transfer row H, power H S H^H. CSD used for **validation**, not a claimed reconstruction of spatial source covariance. Design assumes independent source directions with averaged train/bus PSD, 5% flat floor. L/R coherence in original stereo is descriptive, not coherence between virtual Hearpiece microphones.

Energy fractions relative to 60–2000 Hz after source filtering (2–12 s):

| Source | 60–100 | 100–250 | 250–500 | 60–500 | median L/R coherence, 60–500 |
|---|---:|---:|---:|---:|---:|
| Train | 26.24% | 60.05% | 8.25% | 94.54% | 0.313 |
| Bus | 52.96% | 28.89% | 9.78% | 91.63% | 0.385 |
| Aircraft | 8.32% | 38.51% | 25.53% | 72.36% | 0.237 |

Peak PSD frequencies 53.83, 59.22 and 129.20 Hz respectively. Frequencies below 60 Hz are not included in ANC performance because HRIR extrapolated. Bandpass does not brickwall-filter the source.

D=17 causal approximation, 256 real FIR taps/ref. Offline design minimizes PSD-weighted eardrum residual + 0.2 internal residual, flat outside-band eardrum guard (internal guard 0.1 multiplier), normalized command penalty and ridge. Eardrum transfer known offline only, not a runtime sensor. 16 candidates (2 ears x 4 guard values 0.1/0.5/2/8 x 2 ridge values 1e-5/1e-3). Select on training directions only: worst 500–2000 Hz >= -1 dB, worst 60–500 >0, maximize target aggregate. Both chose guard=0.5, ridge=1e-5. Soft guard, not a guaranteed hard constraint. Compare previous flat-spectrum guard=2 FIR under identical validation.

## Fixed causal recurrence and results

For frozen W and estimated leakage Fhat, actual F, references x0 from source only, u=W*x0+W*(F-Fhat)*u. Strict causal leakage residual; solve zero-state scalar recurrence via scipy.lfilter. Exact linear convolution with FFT numerical roundoff, not a real-time performance claim. Reject nonfinite or peak command >1, no clipping simulation for accepted linear runs. In validation Fhat is insertion 1, F insertion 2. L1 norm of return impulse <1 is sufficient for BIBO stability of this specific frozen scalar residual leakage loop, not for adaptive or feedback ANC. L/R spectral norms 0.9014/0.2045, baseline 0.4445/0.0865. No invalid command runs; max observed spectral command peak 0.08023. All source excitation and voltage scale parameters remain model choices, not hardware measurements.

| Held-out scene (fit2) | flat L | spectral L | flat R | spectral R |
|---|---:|---:|---:|---:|
| Train+bus 15–19 s, indices 49/65 | 0.822 | 0.930 | 0.397 | 0.743 |
| Aircraft 15–19 s, index 83 | 2.584 | 2.414 | 2.770 | 2.711 |
| Bus+train 21–25 s, indices 5/29 | 0.586 | 0.824 | 0.373 | 0.762 |

All numbers are 60–500 Hz eardrum attenuation (positive is reduction). CSD prediction vs waveform Welch agrees within 0.006 dB across 12 combinations; finite-window/transient differences expected. Spectral candidate improves four transport values by 0.108–0.389 dB, slightly reduces aircraft attenuation. Breakdown for first train+bus test: 60–100 L -0.651/R -0.780 dB, 100–250 L +0.973/R +1.421, 250–500 L +3.327/R +3.416. Remaining transport scenes similarly amplify 60–100 Hz. Outside-band eardrum gain on some held-out directions exceeds training guard: horizontal fit2 worst 500–2000 -1.050 L/-1.247 R. Some 2000–20000 Hz filtered-source band-power ratios indicate 4–7 dB amplification for spectral candidate; band contains little input energy, but this is not a safe full-band result. Do not accept candidate or infer acoustic SPL.

## Low-frequency oracle diagnosis

Separate per-frequency complex least squares on TRAIN and averaged PSD; no causality, no constraint on weights, no exact hardware budget. Eardrum objective. Evaluate command penalty c²|U|² for c=0/.05/.5/2. For c=0:

| Band | L/R noncausal dB | L/R command RMS per unit band-limited source | L/R max transfer |
|---|---:|---:|---:|
| 60–100 | 34.05 / 35.65 | 0.1540 / 0.1367 | 0.2163 / 0.1922 |
| 100–250 | 29.24 / 28.49 | 0.0483 / 0.0461 | 0.0810 / 0.0767 |
| 250–500 | 27.82 / 27.26 | 0.00805 / 0.00841 | 0.01576 / 0.01612 |

60–100 requires ~19.1x L / 16.2x R RMS command vs 250–500 (normalized to unit source energy within each band, not actual voltage or battery power). Secondary gain range 60–100 L 1.025–2.500, R 1.170–2.651; 250–500 L 25.50–67.99, R 25.40–64.21 in chosen digital units. At penalty c=.5, 60–100 oracle reduces to 17.97/19.66 dB; at c=2 to 3.62/4.21 dB. This isolates gain/effort tradeoff but does not prove it is the only cause of causal FIR failure. FIR history 256 taps at 44.1 kHz = 5.8 ms, less than one 60 Hz period; longer or stable rational low-frequency memory is a candidate, not a proof that a shorter filter cannot work. Next compare longer FIR and stable IIR-basis design with explicit command and full-band constraints; new source set and independent PANDAR needed. No further tuning on these holdout results as if unseen.

## Reproducibility

Python 3.11.9, NumPy 2.1.3, SciPy 1.15.2 (Windows). Code 9466130abad10669d8131eb0086dc9a85cfeac53: 23/23 tests PASS in 5.068 s; includes CSD phase/PSD propagation, residual leakage recurrence, prefix causality. Low-frequency diagnostic code 1694529ea3576eac8836e3c4a29eaeb4e11d48d7 executed successfully; new module has no separate unit tests. Root APK tests not rerun.

Local registered reports:
- anc-spectral-9466130.json SHA-256 e2b32ab227f5bad021f6169e1b1cd0a5574ef2d6caaef5c7cac26dcd6293c05f (FAIL accepted ANC objective; numerical run complete)
- anc-low-frequency-1694529.json SHA-256 259a882fb72fb7256198d949b39ce22264078dc776d5a0cc892628a7fff7ae8f (PASS diagnostic)

No private data or coefficients published, no physical I/O. See [bench README](../../research/anc-bench/README.md).

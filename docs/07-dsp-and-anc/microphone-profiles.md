# MEMS microphone reference profiles

2026-12-12. CONFIRMED for specified manufacturer parameters only; HYPOTHESIS for their use as component proxies. Neither Infineon nor Knowles part is identified in Human. Model only the component response separately from the measured acoustic plant.

## Primary reference: Infineon IM69D130

S49: manufacturer datasheet v1.0, 2017-12-19, pages 4–5 (Figures 2–7 and Table 1 visually verified). Test VDD 1.8 V, clock 3.072 MHz, 25 °C, 20 Hz–20 kHz unless stated.

| Quantity | Reference |
|---|---|
| Interface/directivity | PDM / omnidirectional |
| Sensitivity at 1 kHz, 94 dB SPL | -36 dBFS typical; -37 to -35 |
| SNR A-weighted | 69 dB at 3.072 MHz |
| Equivalent input noise | 25 dB(A) SPL inferred from 94-69 |
| LF cutoff (-3 dB vs 1 kHz) | 28 Hz |
| AOP | 130 dB SPL at 10% THD |
| Group delay | 70 µs @250 Hz; 15 @600 Hz; 6 @1 kHz; 1 @4 kHz |
| Phase typical | 19° @75 Hz; 2° @1 kHz; -1° @3 kHz |

The manufacturer product page also specifies phase matching tolerance ±2°; do not apply it as an independent random phase at every frequency. The microphone's internal sigma-delta converter is included in the PDM device; external PDM decimation is a separate model, not a second arbitrary ADC. AOP is a distortion condition, not a hard clipping threshold.

Secondary candidate S50 Knowles SPH1642HT5H-1 analog omni: 65 dB(A) SNR is supported by indexed manufacturer datasheet, -38 dBV ±1 dB sensitivity by distributor listing. Full PDF could not be reopened in this session; cutoff and phase curve not confirmed here. Do not assign a 55 Hz cutoff as a verified spec until source checked. Analog gain/ADC and anti-alias filter separate. Neither component is a purchasing recommendation.

## Model hierarchy and implementation contract

M0 ideal: unity normalized pressure-to-sample gain with known declared scale, no noise, no delay. M1 approximate: causal first-order high-pass H(s)=s/(s+2*pi*fc), bilinear digital realization, normalized at 1 kHz, sensitivity/polarity, explicit conversion delay. At 28 Hz use prewarp if required. This approximates low-frequency response, not the full measured response. M2 fit a stable causal response to digitized manufacturer magnitude and phase curves, record fit error and frequency grid. Group delay is derivative of phase; do not add table group delays as independent delays on top of same phase fit. Additional decimator and buffering latency parameterized separately.

Physical input Pa, reference 20 µPa; 94 dB SPL ~1 Pa RMS. Convert dBV and dBFS using explicit RMS/peak reference convention and calibrated gain; don't treat them interchangeably. A-weighted noise levels are not unweighted white-noise RMS. Generate colored independent sensor self-noise from PSD (Fig. 7) with documented one-sided integration and A-weighting normalization, seed per channel. Wind/common environmental noise is a distinct correlated process, not sensor noise. Parameterize tolerances, stable gain/phase differences and saturation; avoid invented chip-specific nonlinearity. Preserve raw samples and record clipping. Absolute SPL claims only after calibration.

S41 HRIR and driver responses have microphone compensation; verify remaining frequency response and units. Apply proposed M only after pressure reconstruction or with a documented correction ratio, not again on recorded DEMAND/ETSI merely to imitate a different microphone. Those recordings are approximate source waveforms or separate array tests, not recoverable free-field truth. Unknown Human values remain null.

# Внешние эталоны ANC и обновлённая стратегия

2026-12-12. Цель: воспроизвести существующие методы прежде дальнейшей оптимизации собственного регулятора. Предыдущие Hearpiece эксперименты сохраняются как диагностика, а не доказательство эффективности. Результаты авторов REPORTED (публикации, часть полных текстов/графиков проверена), локальный импорт и инспекция CONFIRMED, собственное воспроизведение TODO. Все дальнейшие работы офлайн, не Human device profile.

## Научные ориентиры

- S51 Liebich et al., EUSIPCO 2016, mixed-sensitivity H-infinity, Bose QC20 без штатной ANC электроники. Полный текст, страницы 1846–1847/Figs 6–7 проверены: регулятор порядка 20, fs=48 kHz, электронная задержка один отсчёт (без акустики), измеренное ослабление >=10 dB в 70–325 Hz; около 1–2 dB усиления выше 1 kHz и около 5 dB ниже 30 Hz в описании результата. Не все исходные спецификации выполнены, gamma=2.3075, условие робастной устойчивости по измеренному uncertainty bound нарушено в 400–650 Hz; номинальные GM=7.35 dB, PM=71.2°. Не выдавать это за доказанную устойчивость для всех посадок. Повторить подход, не обещать совпадение исходного контроллера без его коэффициентов/точных измерений.
- S45 robust cascade biquad feedback (2021): H2/Hinf-подобная цель, genetic algorithm + simplex; учитывать waterbed и variation.
- S52 cascade biquad feedforward, multiple incident directions (2022): differential evolution, одно- и многоканальные регуляторы; результаты на коммерческих наушниках подтверждают пользу нескольких опорных микрофонов.
- S44 hybrid multi-reference delayless subband: reported improvement 5–10 dB относительно предыдущего hybrid baseline, а не абсолютное подавление; проверить исходную постановку.
- S53 Hilgemann et al. 2025, data-driven uncertainty: более точная оценка множеств неопределённости по измерениям, FIR Q-parameterization; preprint abstract read, full reproduction TODO.
- S54 GFANC headphone implementation: CNN generates combination weights at frame rate, sample-rate control remains separate; device-specific filters must be synthesized. S55 RL-SFANC 2026: published training pipeline, acoustic backend not provided. Not a shortcut around physical causality or stability.
- S56 IEC 60268-24:2023: official scope verified; full standard not acquired. Separate active ON/OFF from passive isolation and total insertion loss. S57 2026 audiometry study abstract: up to ~20 dB ANC for white and tone noise, especially below 1 kHz; some tonal instability also reported. Not a comparable universal mean.
- S58 multirate polyphase feedforward: minimise conversion delay, do not reduce sample rate arbitrarily; use measured latency.

## Second plant: PANDAR

Official preprocessed archive S48 retrieved, local original/acoustic/pandar/PANDAR_database_1.1.zip, 32727917 bytes, SHA-256 c1fd2ae6a664c1bac28121578e403484fe089a2ee42b65b450a614347e63db38. Full ZIP member CRC validation, registered. No publisher hash located. Archive name 1.1, internal root PANDAR_database_1.0 and loader identifies v1.0; do not infer version semantics. Included MIT license.txt (RWTH Aachen 2019); preserve notice if reuse; original private, no redistribution. 109 members: 23 persons, 4 handling, 72 directions, 1 chamber secondary+AFB, 1 electronic backend, 7 MATLAB files, license.

Read representative .ita members via scipy.io.loadmat: MATLAB struct ITA_TOOLBOX_AUDIO_OBJECT with domain, data, samplingRate, channelNames, channelUserData, dataFactor, signalType etc. All four inspected samples fs 48000, signalType energy, factor 1. Person001 time domain 8192x6 float64, channel order SecondaryL/R, FeedbackL/R, PrimaryL/R. Chamber301 frequency domain 4097x2 complex64 PrimaryL/R. Chamber300 time domain 8192x4 SecondaryL/R, FeedbackL/R. Backend201 time domain 8192x4 Direct, LowCut, AAF, Preamp. Units empty in samples. Loader says regularized below 20 and above 20000 Hz, truncated not smoothed; division by Preamp used to separate electronic contribution from secondary/AFB paths. Need reproduce ITA time/frequency normalization and timing using toolbox conventions and cross-check before controller design. Use the actual metadata, not channel order inferred from loader sorting. Primary is relative reference-to-inner transfer, not Hearpiece source-to-all-channel HRIR. Avoid double counting electronics; no eardrum truth from these named channels alone. Do not claim PANDAR is exactly the 2016 experiment.

## Reproducible upstream references

Public GitHub trees inspected via API; filenames confirmed, no code executed, no dependencies installed. API license field null for the four repositories below; do not assume redistribution/modification permission. Check explicit permissions/terms and per-file provenance before use; read as references, implement independently where needed.

| Repo | Found material | Priority |
|---|---|---|
| S59 sholokhovalexey/active-noise-control | anc_design.ipynb, anc/problem.py, anc/constraints.py, DSP SOS code, PANDAR design primer | P0: study constrained FF/FB synthesis and verify equations, especially eardrum vs error |
| S60 Luo-Zhengding/Unsupervised-GFANC | Noise_Cancellation_RealNoise_RealPath.ipynb, real/synthetic primary and secondary MAT, subfilters MAT, pretrained PTH, aircraft/drill/motorbike WAV | P1: inspect notebook and path conventions, reproduce author baseline before port; untrusted model deserialization prohibited |
| S61 Luo-Zhengding/GFANC-Headphone | Main_GFANC_Hard/Soft.ipynb, Main_SFANC.ipynb, real/synthetic WAV; external PXI backend required | P2: study dual-rate architecture, not turnkey controller |
| S62 ShiDongyuan/Multichannel_FxLMS_python_code | Multichannel_FxLMS_algorithm.py, normalized variant, pretraining scripts, test scripts and MAT paths/noise | P1: independently compare multi-reference gradient and delay conventions |

GFANC/SFANC select or combine predesigned filters; do not assume one CNN model guarantees arbitrary device performance. Do not execute downloaded notebooks or pickle/PTH blindly; audit source, licenses and dependencies first.

## Universal experimental protocol (proposed internal engineering targets)

Separate plant selection, controller design, and evaluation. Primary objective is broad low-frequency active attenuation and bounded amplification/stability, not recognition of train/bus labels.

- Synthetic deterministic white, pink, brown and band-limited noise; random tones and harmonic combs, slow frequency drift, multi-tone, swept-frequency transfer measurement, impulses, step in amplitude, intermittent sources. Sweeps diagnose LTI transfer, not an adaptation performance average.
- Spatial: individual directions all azimuth/elevation, incoherent/diffuse-like multi-source ensembles, coherent/correlated sources, moving directions, reverberant field if measured paths available. Use same source to generate matched receivers. Do not convolve already spatial recordings independently as if matched microphone signals.
- Real: transport as regression only; DEMAND office, cafeteria, street, park, domestic/industry, and FSD50K selected machine/fan/construction/voices/transient sound classes (S63). Recorded signals proxy excitation unless matched geometry. Check clip licenses. Hold out entire recording/session/class as possible, subjects and fittings; already inspected ETSI scenes not novel holdout. Wind/contact model separately, not normal far-field source. Evaluate multiple levels, no per-mic normalization.
- Full-band evaluate active ON vs OFF, passive isolation separately where open-ear data available. Plot attenuation versus frequency, band-integrated power 20–60/60–100/100–250/250–500/500–1000/1000–2000 Hz, >=2k, worst direction/fit, convergence, command peak/RMS, saturation, music error and stability. Hearpiece <60 Hz extrapolated; label exploratory. PANDAR below 20 Hz regularized. Use unweighted physical metrics and optional psychoacoustic metrics separately.
- Initial research aspiration: 10–20 dB active attenuation over a substantial low-frequency band (e.g. 70–325 Hz on PANDAR as reference). Not universal product spec or evidence of Human. Predeclare exact acceptance per plant and scenario before fit. Proposed nominal gate: >=10 dB over chosen reference band, robust across held-out fits, no clipping, no unstable modes, explicit outside-band caps and command limits. Determine defensible bounds from plant uncertainty and fixture requirements; no claim of IEC conformity. Compare same plant and latency, no mixing of peak attenuation, averages or passive+active figures.
- Reproduce a fixed feedback controller with sensitivity S=1/(1+GK), T=GK/(1+GK), control transfer K*S; mixed sensitivity Hinf or constrained Q/SOS, full-loop stability and measured uncertainty. Inspect both error and eardrum outputs when available. Then add FF, consider residual leakage denominator, music compensation, and delayless subband/adaptive filter bank. Test all frozen and adaptive modes against same baseline; never assume open-loop FF alone avoids leakage instability.

## Next actions in order

1. Verify ITA conversion and PANDAR timing/electronics; fit nominal/uncertainty sets on training subjects, leave independent subjects and fit categories for validation. Use reference-to-error metrics, not fictitious eardrum.
2. Reproduce a published fixed robust feedback design on PANDAR and compare measured/estimated sensitivity. If exact published coefficients unavailable, label methodological reproduction. Compare feedback and FF/hybrid under same constraints.
3. Audit and reproduce author-provided multi-reference/GFANC example on its own data when permitted. Port independent verified ideas into our modular bench.
4. Generalize to Hearpiece with explicit timing approximations and independent noise scenes; consider new over-ear paths. Only then optimize for hardware Human after acceptance.

No physical I/O, no new ANC result this turn. Source/measurement review and PANDAR import only.

## Hardware-first amendment

See [hardware compatibility gate](hardware-compatibility.md). Prioritize compact fixed SOS and existing factory routes; H∞ and neural methods may be offline design tools. Do not require GFANC inference, long FIR or custom DSP execution on AB1528 until verified. PANDAR reproduction remains a methodological baseline; actual target budgets must govern candidate selection from the start.

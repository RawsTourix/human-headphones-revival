# ANC Research Bench — verification protocol

2026-12-12. Planned experiments (TODO); none executed. All offline, no sound output on physical device. Configuration and thresholds are research choices, not Human specifications.

## Reproducibility

Use fixed seeds, versions, SHA-256 of private inputs, source/repetition/azimuth, channel map, path preprocessing and latency, sample rate, units and source/music gains. Record exact time range, initial controller state, coefficients, applied actuator output, estimated and true paths separately, saturation/fault logs, wall-clock and operation counts. Archive run manifests and WAV/plots privately. Publish only own code and aggregate numerical results after rights review. Same scene, gains and path for ANC-off and compared modes. No per-mode normalization; optional listening exports with same safe gain, not measurements. No live playback.

## Test sequence

| ID | Test | Required result / measurement |
|---|---|---|
| T00 | Synthetic impulse, known sign/delay and convolution | Correct index, polarity, units; no future dependence (prefix invariance); identical streaming states across blocks |
| T01 | Noise and music-only, ANC disabled | Exact linear superposition within floating tolerance; zero controller output; baseline paths retained |
| T02 | FxLMS simple plant | Gradient agrees with finite differences for frozen weights; converges on known causal cancellable case without faults |
| T03 | FxNLMS with two references | Compare single/multi reference; amplitude changes, duplicate/correlated refs, silent refs, model error; bounded outputs |
| T04 | SOFA validation | Read axes, channel names, revision, common delay, units, polarity; compare both insertions, secondary leakage and eardrum vs error paths; unresolved timing blocks controller fit |
| T05 | Feedback-only | Optimize candidate, verify closed-loop internal stability across modeled uncertainty; compare eardrum/error residual and outside-band amplification |
| T06 | Hybrid | Match effective secondary path, verify stability and adaptation under leakage; compare all baselines with same source |
| T07 | Music-only and noise+music | Matched music-only reference, quantify distortion and output headroom, no adaptation runaway |
| T08 | Robustness | Held-out insertion, unseen azimuths/scenes, drift/step in noise, added latency, reference dropout, gain/phase mismatch, clipping/faults |
| T09 | Performance | Runtime, RAM, MACs/sample and state bytes; not evidence of AB1528 suitability |

Start with 44.1 kHz, one ear then both, 128/256 FIR taps per reference, sweep mu, regularization and delay only after synthetic validation. At 44.1 kHz sample interval ~22.68 µs; FIR history length is not processing latency. Proposed deterministic seeds and parameter grids live in configs. For 30-s files split by disjoint time segment and noise scene; don't report tuned segments as validation. Fit on insertion 1, hold insertion 2 for validation; if adjusted on 2 obtain new held-out data. Use directional sources then explicitly approximate multi-source scenes; raw DEMAND arrays for correlation/coherence tests separately. PANDAR [S48] optional independent measured plant, not downloaded in this session. SimInTech optional independent simplified SISO validation.

## Metrics

For identical disturbance and plant, residual noise attenuation A=10 log10(P_off/P_on) in dB, positive means attenuation. Use Welch PSD with same windows/segments, integrated band power (not averaging dB bins), report L/R error and eardrum separately. Near-zero denominators use declared numerical floor and mark invalid comparisons. Report 60–100, 100–250, 250–500, 500–1000, 1000–2000 Hz and above-band enhancement; <60 Hz exploratory only due to HRIR extrapolation. Report transient and settled intervals separately, convergence curve, coefficient norm, actuator RMS/peak, clipping count, maximum sensitivity, margins and poles as appropriate. Include uncertainty across directions, fit and scenes; aggregate with median/worst case and individual runs.

Music target is ANC-off music-only through same plant, not original PCM. Evaluate music-only on/off residual and matched counterfactual mixed runs; nonlinear/adaptive behavior can make decomposition non-additive, so label estimates and do not claim perfect music isolation. Use full waveform error, band gains, coherence; no subjective sound quality metric without listening validation. No fabricated dB curves.

## Proposed gate before measured tests

Synthetic tests pass with documented tolerances (initial float64 deterministic convolution absolute tolerance 1e-10 for normalized toy cases; scale-aware tolerances for physical units); no NaN/Inf or undisclosed clipping, causal prefix invariance, state continuity. Measured-controller candidates must satisfy predefined robust stability and maximum amplification/output constraints over a declared uncertainty set, assessed in simulation and reported even when failed. Initial design objective: attenuate 60–500 Hz without severe enhancement elsewhere; numeric acceptance bounds set after plant characterization and before fitting, not inferred from commercial devices. Any clipping or unstable episode is a failed nominal trial. Fault paths must bound output and disable adaptation; actual physical safety requires separate fixture, calibrated SPL and recovery/authorization gates. No headphone hardware use in this stage.

## Выполненный синтетический контроль · 2026-12-12

CONFIRMED (offline toy model only). Код 96bc548b57dab83c6fbfb874074e590e7099131d; Python 3.11.9, NumPy 2.1.3. 12/12 локальных unit tests PASS (5,600 s); T00–T03 частично покрыты, T07 music-only на идеально известном тракте и проверка клиппинга, T05/T06 только скалярный номинальный feedback и hybrid. T04 и измеренная акустика остаются TODO. Не считать весь протокол завершённым.

Toy plant: два независимых равномерных источника seed 1528, 12000 samples at 44100 Hz; 12 FIR taps, exact known model, feedback gain 0.15 where enabled, FxLMS mu 0.5, FxNLMS/hybrid mu 0.06. Evaluation and error paths deliberately identical. Evaluate last 6000 samples; baseline mean-square 0.00931307694, numerical floor 1e-20.

| Mode | Attenuation dB | Residual power | Peak command | Clips |
|---|---:|---:|---:|---:|
| Off | 0.00 | 9.3131e-3 | 0 | 0 |
| FxLMS | >=179.69 (numerical floor) | 2.894e-26 | 0.28583 | 0 |
| FxNLMS | 143.52 | 4.142e-17 | 0.28583 | 0 |
| Constant feedback | -0.076 | 9.4780e-3 | 0.03675 | 0 |
| Hybrid | 126.35 | 2.157e-15 | 0.28583 | 0 |

The artificial primary path is exactly representable by a short causal inverse; the numbers are **only a numerical correctness check**, not acoustic attenuation, not a ranking of algorithms and not evidence of Human support. Constant feedback slightly increases broadband toy noise; it has not been optimized. Feedback model poles are checked for the assumed scalar loop only. Exact music-only compensation with known paths is a sanity test, not evidence of music preservation with real model mismatch. No audio files, real microphones, measured SOFA, robust SOS design or stereo coupling exercised.

Run: see [bench README](../../research/anc-bench/README.md). Local report SHA-256 and provenance in research log. Root regression suite not rerun; existing code untouched.

## Первый прогон на измеренных трактах · 2026-12-12

CONFIRMED (offline reference only). Адаптер Hearpiece V3 фиксирует SHA-256 всех 4 файлов и использует полный HRIR/DriverResponse; см. [акустические данные](acoustic-data.md). Версия d06635c12e3606d449326fde4b1c6187ba319205, Windows Python 3.11.9 / NumPy 2.1.3: 16/16 тестов PASS за 4,966 с (12 прежних + 4 проверки карты каналов, причинности, масштаба и ошибок). Затем sweep-код 227bb28f0a1530ae0b4a47187c1604ebe1ee2847 действительно выполнен. Общепроектные APK тесты не повторялись.

Условия: 66150 отсчётов (1,5 с) при 44100 Гц, оценка второй половины; одна левая сторона, один фронтальный источник 0°/0° (запись ETSI train L как приближённое возбуждение, causal Butterworth bandpass 60–500 Гц и unit RMS), музыка L с общим коэффициентом 0,03, два опорных MIC, один error, отдельный eardrum. Модельные масштабы: 0,002 Pa на единицу источника, 0,1 V на единицу команды, 100 цифровых единиц/Pa. Они выбраны для эксперимента, не измерены у Human. Вторичный/паразитный модельный тракт первой посадки использован также на второй. Дополнительная причинная задержка драйвера 45 отсчётов. 128 коэффициентов на reference, bound norm=8, command_limit=1. Noise+music residual в eardrum относительно matched music-only off; при адаптации/нелинейности это контрфактический остаток, а не идеально отделённый шум.

Первый шаг mu=0,03, epsilon=1e-8 привёл к клиппингу и защёлкиванию fault в обеих посадках. Нулевое ослабление в оценочном интервале означает выключившийся ANC, а не успешный режим. Файл anc-measured-d06635c.json, SHA-256 9f38befb05b930bf5d61eb9c1b7aba52c9a4bafbabc8a38f8d9c22a0b4e18884. Время off в этом первоначальном отчёте измеряло только расчёт метрик; для производительности не использовать, исправлено в sweep.

Sweep на посадке 1 с epsilon=0,001, без перенастройки на посадке 2:

| mu | 60–500 Hz attenuation dB, insertion 1 | total residual dB | clips / fault |
|---:|---:|---:|---|
| 0 (off) | 0 | 0 | 0 / no |
| 0.0001 | -0.0484 | +0.2960 | 0 / no |
| 0.0003 | -0.5483 | +0.4731 | 0 / no |
| 0.001 | -1.3322 | +0.5459 | 0 / no |
| 0.003 | -2.1264 | -4.8017 | 0 / no |
| 0.01 | 0 (disabled) | 0 (disabled) | 1 / yes |

Код выбирает лучший неклиппирующий адаптивный кандидат mu=0,0001 только для диагностического переноса; ANC-off фактически лучше его в целевой полосе посадки 1. На посадке 2 с тем же mu и моделью посадки 1: +0,0481 дБ (60–500 Гц), +0,0469 дБ total, 0 clips. Значимое ослабление **не достигнуто**, обе попытки зарегистрированы FAIL по цели ANC, не по исполнению программы. Это проверка переноса на другой fit с тем же сигналом, не независимая проверка сцены. Отчёт anc-measured-sweep-227bb28.json, SHA-256 05058e0573d1ac7277efe801c3df147e8acbb375f9dbc6aa9da938320f1d5525. Приватные записи и отчёты не публикуются.

Следующая диагностика: оценить нижнюю границу остатка посредством регуляризованного causal fixed FIR (отдельно от noncausal frequency-domain oracle), сравнить reference preview и secondary delay, спектр/coherence; построить комплексно согласованный low-latency causal secondary approximation и контролировать ошибки ниже/выше полосы. Проверять noise-only перед music mismatch, использовать band-aware adaptation и регуляризацию. Не подбирать шаг бесконечно без проверки достижимости. Robust SOS, MEMS, bilateral model и длительные/held-out сцены не реализованы.

## Синтез фиксированного причинного эталона

[Отдельный отчёт о достижимости](causal-feasibility.md): 24 конфигурации, 20 тестов, guard sweep и streaming с двумя источниками без музыки. Целевая полоса реальной сцены не подавлена значимо. Следующий этап PSD/CSD и независимые шумовые сцены до возврата к адаптации.

## Noise-weighted fixed FIR

[Отдельный отчёт](spectral-design.md): статистика шумов, 16 вариантов, disjoint time windows, aircraft holdout, CSD vs time-domain, mismatch leakage. Целевая полоса транспорта подавлена менее 1 дБ, 60–100 усиливаются; следующие работы — low-frequency constrained synthesis. Не считать T05/T06 завершёнными.

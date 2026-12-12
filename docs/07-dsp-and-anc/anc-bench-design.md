# ANC Research Bench — архитектура и контракты V0.1

2026-12-12. Статус: HYPOTHESIS / проектирование. Стенд исследует алгоритмы на независимом референсном объекте Hearpiece, а не заводское поведение Human Headphones. Ни число микрофонов Human, ни частота, ни DSP-бюджет, ни наличие ANC не подтверждены. Разработка устройства, транспорт, прошивка и физические тесты остаются за условиями device-first. См. [данные](acoustic-data.md), [математику](hybrid-control.md), [микрофоны](microphone-profiles.md), [испытания](anc-experiments.md).

## Цель

Получить воспроизводимый причинный замкнутый акустический эксперимент: внешняя шумовая сцена → физические пути → сигналы микрофонов → цифровые регуляторы → музыкальный сигнал + противошум → драйверы → акустическое давление в точках микрофонов и перепонок. Не использовать алгоритм обычного шумоподавления готовой дорожки в качестве ANC. Офлайн-расчёт не означает доступ к будущим отсчётам.

## Границы и зависимости

Предлагаемая структура, не существующий код:

```text
research/anc-bench/
  pyproject.toml
  README.md
  src/anc_bench/
    environment/   # sources, scene, source calibration
    acoustics/     # plant, SOFA loader, causal path bank
    hardware/      # microphone, conversion, actuator, limits
    controllers/   # fixed, FxLMS, FxNLMS, feedback, hybrid
    simulation/    # sample clock, state, scheduler, run
    evaluation/    # attenuation, music error, stability, reports
    optimization/  # constrained controller fit
    profiles/      # schemas, reference descriptions
  experiments/     # configs, CLI, reproducible suites
  tests/           # synthetic and optional local-data tests
```

Python/NumPy/SciPy/h5py — initial backend; SciPy SOS and resample_poly, FFT convolution only for known exogenous inputs or verified streaming equivalents. Numba optional after profiling, not required for first correctness tests. Separate dependency lock, no changes to APK tools. CLI first, GUI (PySide6/Plotly) and SimInTech cross-check later. Unity is not required. Existing tools/audio_probe.py remains independent regression control. No live audio I/O or Bluetooth backend. Tests with private archive explicitly opt in; CI uses synthetic inputs. No copyrighted audio, raw dataset or SOFA copies in repository.

## Interfaces

| Boundary | Data / responsibility |
|---|---|
| Scene | source samples (T,Q), source azimuth/elevation, calibrated or relative units, seed, start, covariance; never independently normalize mic channels |
| PathBank | coefficients (target,source,tap), rate, delay convention, gain units, validity, profile and source hashes; distinct P (external), S (driver-to-error), F (driver-to-reference), E (driver-to-eardrum) |
| AcousticPlant | pressure contributions from source and actuator histories; all paths including cross-ear when available |
| Microphone | pressure → electronic sample, gain/polarity, response, self-noise, clipping, ADC/decimator, delay; separate from plant |
| Actuator | normalized digital command → volts, delay and saturation; driver electroacoustic path in plant exactly once |
| Controller | consumes available reference/error samples and known music only; reset/state, limits, coefficients, adaptation enable; no access to hidden noise truth or future samples |
| Runner | integer sample clock, same ordered inputs and initial state per mode; offline only, records raw branches and faults |
| Evaluation | eardrum and error microphone separately, source components, spectra, diagnostics; may use simulator truth only for metrics |
| ExperimentConfig | version, dataset selection, repetition, paths and hashes, units, controller, seed, rate, gain and safety bounds |
| RunResult | version/hash, config, metrics, coefficient histories, saturation flags, timestamps, paths of private artifacts |

Reference profile: 44.1 kHz (Hearpiece), per ear two reference channels OuterVent/Concha, InEar error, Eardrum evaluation, inner driver actuator, Entrance optional. Keep full 10 receiver / 4 driver axes from raw SOFA; select subsets explicitly. Use both measured insertions; no arbitrary mixing between repetitions. Separate ear controllers first, cross-ear coupling available in plant, joint MIMO later if justified. This is a chosen topology for research, not Human BOM.

## Modes and causality

1. Ideal synthetic plant: simple known causal filters, exact model, no sensor noise; validate signs, states, convergence and metrics.
2. Measured reference plant: verify time axes, units and selected paths; add source scene and calibrated/relative gains; compare feedback/off/feedforward/hybrid.
3. Reference hardware perturbations: physically plausible microphone filtering, independent noise, gain mismatch, delay and saturation, secondary-path model mismatch, actuator leakage and fit variation. Do not imply hardware calibration.

At each sample, derive pressure from exogenous noise and *previously available* driver history; acquire microphone values through causal sensor states, compensate known music as defined in control spec, calculate controller command, mix/limit and enqueue actuator, update adaptive state for next sample. Explicit compute/conversion latency. If measured zero/direct feedthrough creates an algebraic loop, resolve physically justified scheduling (or solve explicitly in linear validation), never silently shift individual paths. State carries across blocks; offline whole-file convolution for microphone response to current adaptive output is invalid. Partitioned convolution must preserve causality and documented latency. Verify no lookahead with prefix-invariance tests.

## Integration

Shared conceptual boundary to future Human Lab Acoustic/Hardware layers: versioned path banks, device-independent controller API, measurement result schema. No forced migration of existing files. Implement generic benchmark in a separate branch only after user authorizes implementation; actual Human profile requires measurement and independent evidence. See [strategy](../13-research-strategy/README.md).

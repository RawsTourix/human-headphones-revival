# ANC: hardware-first compatibility gate

2026-12-12. По приоритету владельца. Цель — реализация на оригинальной аппаратуре Human Headphones 2019 без замены компонентов. Это проект требований, не доказательство поддержки и не разрешение на аппаратное вмешательство.

## Evidence

CONFIRMED: маркировка AB1528 на фотографии S27; штатный Blend по описанию устройства; в APK S28–S30 имена CIRRUS_MIC1/2/3_COUPLING_TEST_HP (0157–0159), MIC3_ROUTE_OVER_BT (015A), PLAYBACK/TX/RX_DSP_TRANSPARENT (015C–015E), APPBLE_CIRRUS_REG_READ/WRITE (0138/0139). PEQ S29 — шаблоны выбора режима, не подтверждённый произвольный biquad setter; OTA dspParam.dsp — имя, файл отсутствует. См. [android](../04-original-app/android.md), [hardware](../02-hardware/README.md), [AB1528](../03-airoha-ab1528/README.md).

HYPOTHESIS: отдельный Cirrus codec/DSP может выполнять low-latency audio processing, AB1528 — Bluetooth/control; неизвестны модель Cirrus, физическое присутствие и функция, число независимых MIC, расположение audio mixer. APK-команда не доказывает реализацию в серийной прошивке. Cirrus CS47L90 (2016) как пример поколения поддерживает ANC и programmable DSP [S64], не кандидат идентификации без маркировки. AB1520H 96 MIPS ZSP нельзя переносить на AB1528. Современные AB1562/1585 с интегрированным ANC [S65] не доказывают возможности AB1528.

## Priorities

P0 reuse factory low-latency filter/ANC/Blend routing if available; coefficient configuration before new firmware code. Transparency route alone does not guarantee correct compensation: phase and delay, mix, filter freedom and stability must be verified.
P1 fixed compact SOS-IIR feedforward or feedback; prefer 2–4, then 8 sections per route as experimental budget scenarios, not actual hardware limits. Feedback only if internal MIC and actuator accessible in same low-latency loop. FF only with reference channel. Hybrid if both. Stable coefficients alone do not establish closed-loop stability.
P2 small local bank of validated fixed filters, optional slow selection on device or phone if supported. Verify all interpolated/switched states and transients; no unchecked live weight changes.
P3 FIR/FxNLMS if programmable DSP, simultaneous channels and compute/latency budget actually permit. Large FIR is offline comparator until evidence. Neural network optional offline design aid, never required in sample-rate loop. GFANC on-device inference deferred; phone as slow supervisory selector is hypothetical, not Bluetooth audio feedback.

## Illustrative computation (one side, 48 kHz)

SOS direct form II transposed: 5 multiplications, 4 additions and 2 states per section per sample, assuming a0 normalized. 4 sections ≈0.96 million multiplications/s, 8 ≈1.92, 12 ≈2.88. Three routes with four SOS each (2 FF + 1 FB) ≈2.88 M mult/s. Excludes signal conversion, mixing, memory overhead and compensation. FIR two references × N taps: 2N MAC/sample; N=128 → 12.288 MMAC/s, N=256 → 24.576, N=2048 →196.608. Adaptive filtered-X adds secondary filtering, coefficient updates and normalization; do not equate these figures with MIPS or assume available capacity. Actual sample rate, numeric format, MAC throughput, cycle headroom, memory, latency all unknown. Report these as model complexity only, not board benchmarks.

Fixed point: evaluate illustrative 16/24/32-bit storage and wider accumulator, coefficient scaling, saturation, rounding, limit cycles, pole movement, quantized closed-loop stability, worst-case headroom; identify actual Q format before export. Sample/streaming latency not filter history length. No assumed block size. All processing must preserve music playback, transparency and calls as applicable. No sample-rate ANC via ordinary Bluetooth round trip; phone can only supervise slow control if protocol supports it.

## Gates

1. Static research: map Cirrus command callers, firmware targets and data layouts; identify chip markings from available photographs/FCC/parts docs; determine factory routing evidence and safe read-only candidate queries. No physical probing or guessing register writes.
2. After device acceptance/authorization: read-only version/mode/state inventory, establish actual parts and MIC/driver routes, sample rates, local delay, available filters and coefficient/control interface, DSP tools and recovery. Unknown properties remain null, do not fill from related SoCs.
3. Offline design: reproduce established compact feedback/SOS methods on PANDAR, then Hearpiece, universal fields; compare attenuation, full-band enhancement, margins, compute, states and quantized sensitivity. H∞, evolutionary optimisation, neural networks may run on PC without implying target inference. Same constraints for all candidates. No physical I/O.
4. Target deployability: confirm factory config or supported code path, exact numeric format, rate, routing, cycle and memory budget under playback; compare reference vs fixed-point implementation; validate fail-safe/rollback on fixture only after recovery and explicit approval. No hardware writes now.

If factory route supports only fixed low-latency filters, optimize those. If no suitable path exists, report the blocker rather than assume that software solves physical constraints. PANDAR remains independent methodological benchmark, not Human hardware. No actual compatibility or performance claim.

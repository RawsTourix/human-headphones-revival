# Причинная достижимость ANC — первый синтез FIR

2026-12-12. CONFIRMED: вычислительные эксперименты на Hearpiece V3 DV0001. HYPOTHESIS: низколатентные аппроксимации как варианты исследовательского объекта. Не Human, не аппаратное испытание и не принятый регулятор.

## Временная модель и постановка

HRIR сохраняется полностью; одинаковый 44-отсчётный сдвиг источника для всех приёмников сокращается в относительных передаточных функциях. Для сырого DriverResponse G_raw с отрицательным началом -44 целевой комплексный отклик при добавленной задержке D: G_D = G_raw * exp(j*omega*(44-D)). D=1,9,17,45 samples. D=45 сохраняет весь исходный FIR и один дополнительный отсчёт; меньшие D требуют аппроксимации, а не простого crop.

После сдвига сохраняется доступный причинный хвост, h[0]=0; первые 96 причинных коэффициентов корректируются регуляризованным комплексным МНК. Веса ошибки: обратная амплитуда целевого отклика с floor 0,002 от максимума, вес 1 в 60–2000 Hz и 0,02 вне; real coefficients, ridge 1e-4 от среднего диагонального элемента. Это не доказательство физической минимальной задержки и не идентификация реальной электроники. На сетке FFT8192 проверены ошибки амплитуды/фазы в двух полосах. Максимумы по четырём выбранным путям каждой стороны и обеим посадкам в 60–500 Hz:

| D (samples) | added ms | L dB / deg | R dB / deg |
|---:|---:|---:|---:|
| 1 | 0.0227 | 2.748 / 15.472 | 1.425 / 10.617 |
| 9 | 0.2041 | 1.644 / 9.082 | 0.770 / 6.285 |
| 17 | 0.3855 | 0.652 / 3.136 | 0.274 / 2.508 |
| 45 | 1.0204 | 0 / 0 | 0 / 0 |

D=17 выбран для последующей диагностики как компромисс точности целевой полосы. Не заявлять точность между частотными отсчётами, вне проверенной полосы или для других устройств. Точные задержки ADC/DAC и hardware неизвестны.

## Синтез

Одна сторона и один actuator; два reference, один error, отдельный eardrum. Идеальное вычитание driver leakage, no music, линейные нормализованные пути; прежние Scaling 0.002 Pa/source unit, 0.1 V/command, 100 sample/Pa. Для источника q: X_q = [H_ref1,q,H_ref2,q], D_q = H_error,q, U_q = X_q W. Минимизировать сумму по частотам и направлениям |D_q+S U_q|² + 0.05²|U_q|² плюс ridge для вещественных причинных FIR. PSD условно равномерный, независимые равномощные источники; частотный вес 1 в 60–500, 0.1 в (500,2000], 0.005 иначе; прореживание выше 2000 с квадратурной поправкой. Ridge=0.001 от средней диагонали нормальной матрицы. Решение real normal equations. Не глобальный оптимум по всем контроллерам, только регуляризованный конечномерный эталон.

Обучение: посадка 1, 8 азимутов 0:45:315° на горизонтали. Проверка: оставшиеся 40 азимутов посадки 1, все 48 посадки 2. 64/128/256 коэффициентов на reference, 2 стороны × 4 delays × 3 lengths = 24 конфигурации. Тренировочный непричинный oracle: отдельный комплексный least squares на каждой частоте, без ограничений усилия, шума и причинности; для error и eardrum отдельные оптимумы. Oracle оценивает верхнюю границу для выбранного линейного ансамбля, не достижимое устройство. Eardrum oracle L 27.34 / R 26.16 dB; error oracle L 28.39 / R 27.56 dB. Не считать разницу с причинным FIR только эффектом задержки — добавлены регуляризация, целевая точка и штрафы.

## Результаты

Агрегированная мощность на eardrum, 60–500 Hz, незадействованные горизонтальные направления посадки 1 / все горизонтальные посадки 2, 256 taps/ref:

| D | L unseen / fit2 dB | R unseen / fit2 dB |
|---:|---:|---:|
| 1 | 6.18 / 6.25 | 6.36 / 6.03 |
| 9 | 6.17 / 6.22 | 6.32 / 6.01 |
| 17 | 6.15 / 6.18 | 6.26 / 5.95 |
| 45 | 3.32 / 3.31 | 3.24 / 3.07 |

D=17 на fit2 даёт внеполосное 500–2000 Hz усиление 3.77 dB L / 4.15 dB R в среднем, D=45 ещё хуже. Поэтому варианты не приняты. 256 taps при 44.1 kHz — длина истории 5.80 ms, не такая же задержка вычислений. Данные по всем длинам и ошибкам в private report.

## Ограничение внеполосного усиления

Дополнительный штраф на eardrum residual в 500–2000 Hz и уменьшенный выше (0.02 множитель мощности, прореживание не компенсировано отдельно в этом дополнительном штрафе; это выбранная численная функция). D=17, 256 taps/ref. Sweep guard=[0,0.1,0.5,2,10], выбирали только на 8 обучающих направлениях: worst direction 500–2000 attenuation >= -1 dB, worst 60–500 >0, максимальный aggregate target-band. Это soft penalty и проверка, не формальное hard constraint. Обе стороны выбрали guard=2. Данные горизонтальной проверки уже анализировались в первом опыте; не считать повторный анализ новой независимой валидацией. 39 прочих направлений посадки 2 — дополнительная проверка.

| Scenario | L target / outside aggregate dB | R target / outside aggregate dB |
|---|---:|---:|
| Train | 3.25 / (worst -0.18) | 3.59 / (worst -0.79) |
| Unseen horizontal fit1 | 3.25 / +0.64 | 3.59 / -0.43 |
| Horizontal fit2 | 3.17 / +0.17 | 3.44 / -0.54 |
| Other directions fit2 | 3.17 / +0.81 | 3.42 / -0.16 |

Worst outside on other directions fit2: -1.26 dB L / -1.18 dB R, violating training limit. Internal error outside can amplify more. Not accepted.

## Streaming and real recorded excitation

Frozen weights; insertion 2, direction indices 49,65 (30°/30°,150°/-30°), 1 s at 44.1k, noise-only, train-L and bus-L ETSI files as approximate source waveforms, causal 60–2000 Hz Butterworth and unit RMS individually per source (not per mic). Exact leakage compensation uses actual insertion 2 in this diagnostic, not blind model transfer. Separate left/right simulations, no inter-ear coupling. Compare independent scipy lfilter prediction with causal sample-by-sample Bench. Evaluation second half, Welch PSD. L waveform max difference 4.77e-15, R 3.33e-15; zero clips/fault, peak commands 0.05865 / 0.06551. Yet eardrum attenuation 60–500 Hz L +0.0333 dB / R -0.2493 dB; 500–2000 L -0.6908 / R +0.4260 dB. Thus flat-spectrum design does not guarantee useful real-noise attenuation. Cause hypotheses: spectral weighting, short duration, source correlations, delay, model fit; not yet isolated. No claimed ANC success. Next: inspect frequency-resolved residual and measured source PSD/CSD, optimize across distinct noise segments/scenes with explicit outside-band bounds; preserve holdout. Do not tune on all data.

## Reproduction and evidence

Code f3b9d6e6d253f4076f586f4d8dca3a8d186a2824 (frequency design), a1458ef18b2a16357e41ad9c0d59b48cdf9015fd (guard + streaming). Windows Python 3.11.9 NumPy 2.1.3 SciPy 1.15.2. 20/20 unit tests PASS (4.936 s and 5.286 s respectively), root APK suite not rerun. Report files in private experiments/results:
- anc-feasibility-f3b9d6e.json SHA256 4c7f60de32c647c50b8afe2b6f22345843619e7eeba3f74602fbc5ddadfc3515
- anc-guard-a1458ef.json SHA256 53c8b90fe3f64d49e7d81abb0dedb04f47a630426f0ef531ad3f9275e8d37296

Both registered. Frequency audit PASS as numerical diagnostic; guard experiment FAIL for meaningful real noise attenuation. See [bench README](../../research/anc-bench/README.md). No raw data, music, audio output, or hardware operations. PANDAR comparison not yet performed.

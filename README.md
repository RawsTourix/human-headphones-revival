# Human Headphones Revival

Open research into the discontinued Human Headphones (2019): hardware, Airoha AB1528, firmware, Bluetooth protocols, DSP and a future companion app.

**Status (2026-12-12):** static analysis of three Android APKs (PR #1), device-first strategy and Human Lab V0 design (PR #2), and Stage II offline investigation (PR #4) are merged. The original APKs and 8 KiB reference bootcode are imported and verified in the private archive; partial BLE/OTA specifications, mock experiments, CRC checks and candidate 80251 analysis are available. An independent ANC research dataset has been prepared using measured Hearpiece acoustics and recorded environmental noise. No full firmware dump, physical device validation, operational digital twin or ANC controller exists yet. ANC support and feasibility on Human hardware remain unverified.

- [База знаний / Research documentation](docs/README.md)
- [Дорожная карта](ROADMAP.md)
- [Стратегия исследования конкретного устройства](docs/13-research-strategy/README.md)
- [Human Lab V0 — архитектурный проект](docs/13-research-strategy/human-lab-design.md)
- [Этап II — офлайн-исследование](docs/13-research-strategy/stage-ii.md)
- [Подготовленные акустические данные для ANC](docs/07-dsp-and-anc/acoustic-data.md)
- [Результаты анализа Android, протокол и OTA](docs/04-original-app/README.md)
- [Воспроизведение анализа и тесты](docs/04-original-app/reproduce.md)
- [Правила работы исследовательских агентов](AGENTS.md)

## Repository layout

`docs/` — technical evidence, sources and strategy; `tools/` — offline research utilities; `tests/` — synthetic/offline regression tests. Run `python -m unittest discover -s tests` from the repository root. Keep original binaries, dumps, private captures, decompiled listings, music and research audio datasets in a separate local archive, not in this checkout. Stage II reported 23 passing tests plus two skips without private inputs, and 25 passing with the private corpus; these historical results are not a fresh CI run.

The project prioritizes non-destructive inspection, preserving factory firmware and calibration, and reproducible evidence. Do not flash unverified firmware. Documentation is primarily in Russian; identifiers and source titles retain their original language. Third-party material remains subject to its respective licenses.

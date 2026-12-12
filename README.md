# Human Headphones Revival

Open research into the discontinued Human Headphones (2019): hardware, Airoha AB1528, firmware, Bluetooth protocols, DSP and a future companion app.

**Status:** static analysis of three Android APKs completed (PR #1); an 8 KiB reference bootcode and partial BLE/OTA specifications recovered. No full firmware dump, hardware validation or custom firmware yet. Device-first strategy and Human Lab V0 design merged (PR #2). The local archive structure and importer are prepared; importing original materials is pending. Awaiting further research instructions and physical device acceptance. ANC feasibility remains unproven.

- [База знаний / Research documentation](docs/README.md)
- [Дорожная карта](ROADMAP.md)
- [Стратегия исследования конкретного устройства](docs/13-research-strategy/README.md)
- [Human Lab V0 — архитектурный проект](docs/13-research-strategy/human-lab-design.md)
- [Результаты анализа Android, протокол и OTA](docs/04-original-app/README.md)
- [Воспроизведение анализа и тесты](docs/04-original-app/reproduce.md)
- [Правила работы исследовательских агентов](AGENTS.md)

## Repository layout

`docs/` — technical evidence, sources and strategy; `tools/` — offline research utilities; `tests/` — synthetic/offline regression tests. Run `python -m unittest discover -s tests` from the repository root. Keep original binaries, dumps, private captures and decompiled listings in a separate local archive, not in this checkout.

The project prioritizes non-destructive inspection, preserving factory firmware and calibration, and reproducible evidence. Do not flash unverified firmware. Documentation is primarily in Russian; identifiers and source titles retain their original language. Third-party material remains subject to its respective licenses.

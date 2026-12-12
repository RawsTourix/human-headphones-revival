# 10 — Инструменты и архитектура

| Инструмент | Роль |
|---|---|
| [JADX](https://github.com/skylot/jadx) | Java/Kotlin Android APK |
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) | Native code, firmware, ISA modules |
| [nRF Connect](https://apps.apple.com/us/app/nrf-connect-for-mobile/id1054362403) | BLE discovery/GATT |
| [Wireshark](https://www.wireshark.org/) | Анализ доступного трафика собственного устройства |
| [Bleak](https://github.com/hbldh/bleak) | Python BLE |
| [Binwalk](https://github.com/ReFirmLabs/binwalk) | Поиск структур и сигнатур |
| Python, hex editor, strings, SHA-256 | Инвентаризация, разбор и сравнение |
| RACE Toolkit / Firmware Parser / FOTA Mod | См. [существующие проекты](../08-existing-projects/README.md) |

## Предлагаемая архитектура (пока только концепция)
- Human Connect: транспорт BLE, модели протокола, безопасное read-only CLI, тесты.
- Human Firmware: локальные дампы, анализ MCU/DSP, экспериментальные патчи при подтверждении восстановления.
- Human Studio: мобильное приложение с независимым слоем протокола и проверкой возможностей устройства.
- Измерительный стенд: симуляция и воспроизводимые акустические испытания.

Сначала статический анализ и библиотека протокола, затем интерфейс штатных функций, далее DSP. Не добавлять исходники до понимания задачи. Для каждого внешнего проекта фиксировать URL, commit/tag, лицензию, версию инструмента, поддержанные модели и ограничения. Использовать легально доступные материалы; не выкладывать proprietary SDK, дампы или ключи.

## Реализовано · 2026-12-12

[Офлайн-инструменты и тесты S28–S31](../04-original-app/reproduce.md) проверяют APK, извлекают каталог, декодируют кадры и сверяют сохранённый bootcode. Радиотранспорт не реализован.

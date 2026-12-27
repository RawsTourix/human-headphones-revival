# Human Connect · спецификация для пассивного клиента

**CONFIRMED, статически, S28–S30, 2026-12-12.** Подробные смещения относятся к S29, classes2.dex. Сведения о поведении устройства остаются UNVERIFIED. Числа ID шестнадцатеричные, позиции байтов с нуля. [Каталог](catalog.csv) содержит 384 строки деклараций, включая маски, размеры, дубли и служебные значения. Это не 384 действующие команды. Пустое поле означает отсутствие в указанном классе. Например, 0115 имеет два имени в BLECommandType. Нельзя разрешать коллизии только по имени.

Значение CommonDefines.PROTOCOL_VERSION во всех трёх APK равно 0x003B. Это декларация библиотеки. Согласование версии на линии не подтверждено.

## Обнаружение и сессия

1. DeviceManager$ScanUtility$scanDataObservable$1$2.apply, 0x20ebb8. RxBleClient в состоянии READY, setScanMode(2), пустой массив ScanFilter. Поле airohaServiceUUID само по себе не доказывает фильтрацию.
2. В $1$3$1.call 0x20ec4c берутся полные scanRecord.bytes. SerialNumber$Companion.fromManufacturerData ищет 08 FF. Основная форма после маркера — 05 E1, затем пять байт с первым 52 (Creator, ASCII R) либо 4C (Joiner, L). Есть альтернативная ветвь для семи байт с идентификатором роли сразу после маркера. Уточнение [BT-0.5](../05-bluetooth-protocol/discovery.md) — BigInteger.toByteArray даёт 00 E1 05, индексы 1 и 2 корректны. На экземпляре подтверждён вариант E1 05 с пятью байтами после него (WinRT CompanyId 0x05E1). Для собственного парсера ограничить поиск границами AD-структуры и отклонять усечённые поля. Не считать префиксы ролей гарантией физической стороны.
3. DeviceManager$Headset.connectBLE → AirohaLinkImpl$connect$3.apply (0x25599c) → establishConnection(false) → MtuNegotiationObservableTransformer, попытка requestMtu(255) в apply$3. Итоговый MTU нужно измерить. Ошибки соединения, disconnect и success разделены в Headset$connectBLE$2.
4. **Важная асимметрия.** Подписка setupNotification в connect$4$1.apply (0x255b04) идёт на Airoha Notify. Обе версии HumanAirohaLink.sendCommandData (0x25b524, 0x25b3dc) пишут в Human ReadWrite через AirohaLinkImpl.write → writeCharacteristic. Это подтверждается и в S28/S30. Фактические handles, свойства и требования bonding нужно снять с GATT-сервера. [BT-1A](../05-bluetooth-protocol/bt1a.md) установил handles и объявленные свойства. [BT-1B](../05-bluetooth-protocol/bt1b.md) подтвердил передачу 0116 и 10-байтовый ответ на Creator. Правила доступа других команд остаются неизвестными.

| Назначение по CommonDefines | UUID | Свидетельство |
|---|---|---|
| Human service | 5052494D-2DAB-0541-6972-6F6861424C45 | Также присваивается UUID_AIROHA_ADVERTISE_SERVICE |
| Human read/write | 43484152-2DAB-5241-6972-6F6861424C45 | TX приложения |
| Human notify | 43484152-2DAB-5141-6972-6F6861424C45 | Объявление |
| Airoha service | 5052494D-2DAB-0341-6972-6F6861424C45 | Объявление |
| Airoha notify | 43484152-2DAB-3141-6972-6F6861424C45 | RX приложения |
| Airoha write | 43484152-2DAB-3241-6972-6F6861424C45 | Объявление, также FakeRxBleDevice |

HomeFragmentViewModel$updateOnConnectionStateChange$3.accept (0x22ea88) вызывает 0129 → 0100 → 0125 в одной ветви и 0129 → 0143 в другой. Это порядок вызовов, асинхронные ответы не обязаны приходить так же. Разделять состояние каждой чашки и каждого подключения. Не переносить порядок на OTA.

## Кадры GATT

Command.setHeader 0x257d94, ByteUtil.getByteArrayFromInt16 0x257080, Packet.getIntFrom2Bytes 0x25d0b4. Запрос и ответ Command имеют формат **u16be ID | u8 flags | u16be packetId | payload**. По умолчанию flags и packetId нулевые. В обычном конструкторе нет отдельной длины или CRC. Например, синтетический запрос батареи — `01 00 00 00 00`. Notification.getNotificationId/getPayload (0x25cbf8/0x25cb70) используют только **u16be event | payload**.

- Первый байт в Headset$connectBLE$2.onReceiveBytes поступает после onReceiveRawBytes. S28/S30 различают 01 (Command) и 30 (Notification). S29 обрабатывает также 70 как Command и B0/F0 как ответ загрузчика. Прочие префиксы не получают такую диспетчеризацию.
- Command.getCommandIdWithoutAck маскирует 7FFF, isAcknowledgment использует 8000. Входной фильтр сам по себе не принимает 81 как 01. Наличие маски не доказывает, что устройство ставит ACK. Не применять её к ID загрузчика.
- Биты flags — 01 фрагмент, 04 контрольная сумма, 08 конец. DeviceManager.handleMultipacketCommandResponse (0x20fd68) и PartialCommandCacheImpl.addPartialCommand (0x216980) используют тип, номер и терминальный флаг. Фрагмент 0 открывает запись. Для независимого клиента сохранять исходные части, отклонять пропуски и конфликтующие повторы, сбрасывать при разрыве. Семантика checksum проверена только для XSAM. CLI сознательно не склеивает неизвестные потоки.

## Прикладные сообщения

Опорные классы HumanAirohaLink, Constants$DeviceCommands, DeviceManager.handleCommandResponse (0x211514), handleNotification (0x211c0c). В таблице указан смысл, известный клиенту. Для значений без описанного формата хранить исходные байты.

| ID | Операция | Полезная нагрузка |
|---|---|---|
| 0100 / 302C | Заряд, ответ / событие | BatteryLevels (0x256fc0) при длине 2 читает Creator, Joiner из 0,1, иначе 4,9. Длины меньше 10 кроме 2 отклонять. |
| 0101 / 3025 | Режим Cirrus | Первый байт AudioModeStates, для 08 ещё один байт Blend. |
| 0116 | Версия | DeviceFirmwareVersion (0x259674) — major=p[0], software=p[1] & 7F. Airoha, BSAM, LSAM, NXP из 2,3,4,5 при длине 6 и 3,5,7,9 при длине 10. |
| 0129 | Multipass | Минимум 6 байт. С начала assistant, prompts==1, autoPause==1. Последние три — clasp==1, mode, аргумент режима. Середину сохранять. |
| 010E / 010F | Ассистент, чтение / выбор | PHONE=0, INTERNAL=1, NONE=2 |
| 0112 / 011D / 0125 | На голове / застёжка / зарядная станция | Сопоставить с 3007 / 3029 / 3002 |
| 0128 / 012A / 012C | MMI / аудиоподсказки / Classic name | Для имени длина в первом байте и затем строка |
| 0143 / 0144 | Текущее / все сопряжённые устройства | PairedDevice, данные приватны |
| 7015 | setAudioMode | Один байт режима, см. [аудио](android.md) |
| 701B / 704D / 704E | Подсказки / включение сенсора / запрос сенсора | Для setters Enabled.OFF=0, ON=1 |
| 703C / 703D | Classic / BLE name | Методы renameBTClassicDevice и renameBLEDevice используют UTF-8 |
| 3009 | Жест | p[0] — код, p[1] — Side (BC left, AB right). Свайпы вверх, вниз, вперёд, назад = 1–4, tap=5, double tap=6, down=7, up=9. TWO_FINGER_TAP=8, OVERLAP=16 и IMU=17 есть в CommonDefines.TouchGestures, отсутствуют в Gesture. |
| 300F / 3015 / 301A / 3038 | Keyword / MMI / ошибка / состояние сенсора | Имена из DeviceEvents |
| 302F | Событие NFMI | NFMIState содержит OutOfRange=0 и InRange=1. Радиопротокол и маршрутизация звука между чашками из этого не следуют. |

**Нюанс версий.** В getBuildType S28/S29/S30 (0x23f884/0x2594b0/0x245a3c) результат AND с 0x80 приводится к signed byte и сравнивается с положительным 128. При установленном бите получается −128. Поэтому метку Full/Baseline клиента нельзя использовать как надёжный признак. Декодер сохраняет исходный бит.

## Точки проверки в classes2.dex

| Метод (code_off) | S28 | S29 | S30 |
|---|---|---|---|
| SerialNumber$Companion.fromManufacturerData | 2434c4 | 25e604 | 24967c |
| Headset$connectBLE$2.onReceiveBytes | 2068e8 | 20e5e0 | 20bd00 |
| Command.setHeader | 23f088 | 257d94 | 245240 |
| HumanAirohaLink.getBattery | 24083c | 25adf0 | 2469f4 |
| HumanAirohaLink.getFirmwareVersion | 240914 | 25aeec | 246acc |
| HomeFragmentViewModel.onBlendButtonPressed | 21b5a8 | 22f104 | 220aac |
| HumanAirohaLink.setAudioMode | 240cdc | 25b780 | 246e94 |
| AudioMode$Companion.fromBytes | 23dbe4 | 25663c | 243d9c |

**TODO.** Начать с пассивной записи собственного Android HCI snoop, пометить версию ПО, роли, время, транспорт, действие и направление. Сопоставить подписку и первые запросы, проверить фактический ACK, частичные ответы, сопоставление жестов и флагов. Серийные номера, адреса, данные сопряжения и полные журналы не публиковать.

## Два разных отсчёта питания · 2026-12-12

**CONFIRMED в S28–S30, статический анализ classes2.dex.** ID события читается из начала пакета. Далее P = bytes[2:]. При разборе сохранённых трасс хранить исходный пакет, отдельно отмечать недостаточную длину и неизвестные хвосты.

| ID | Минимум P | Путь Android |
|---|---|---|
| 3001 | 1 | Notification.getPayloadInt берёт bytes[2], ByteUtil.getUint16FromByte применяет маску 255. ClassicOffTimerChargerEvent.secondsToOff — один беззнаковый байт, отключение Classic на зарядке по имени события. |
| 301F | 1 или 3 | P[0] != 0 означает активный отсчёт. При нуле PowerDownEvent(false) задаёт secondsToSleep = 0. Иначе IntRange(1,2) выделяет два байта, результат getUint16FromBytes идёт в secondsToSleep. |

При активном 301F пара (a,b) обрабатывается как (sign_extend_8(a) & 0xFF00) | (b & 0xFF). У aget-byte знаковое расширение, сдвига на восемь нет. Любой a < 128 даёт старшую часть 0, остальные дают 0xFF00. Это отличается от обычного u16be в 65 024 из 65 536 пар. Для синтетических 01 2C арифметика приложения даёт 44, u16be даёт 300. Для 80 01 получаем 65281 против 32769. **UNVERIFIED** формат передатчика, достижимость этих значений и влияние на реальное выключение. Недопустимо исправлять трассы по гипотезе или отождествлять 3001 с 301F.

| Сборка | DeviceManager.handleNotification | вызов getPayloadInt / getUint16FromBytes (относительные) | ByteUtil одно / два | ClassicOffTimerChargerEvent(I) / PowerDownEvent(Z,I) |
|---|---|---|---|---|
| 407108 | 20909C | +0650 / +032E | 23E628 / 23E640 | 23EBE8 / 2426E0 |
| 653605 | 211C0C | +08AE / +056A | 257168 / 257180 | 257728 / 25D820 |
| 1362323 | 20E4B4 | +0650 / +032E | 2447E0 / 2447F8 | 244DA0 / 248898 |

Hex code_off и смещения в байтах. S29 Notification.getPayload 25CB70, getPayloadBoolean 25CAF0, GattPayload$DefaultImpls.getBoolean 25A038, getPayloadInt в Notification 25CC18. HomeFragmentViewModel$onFragmentResumed$$inlined$apply$lambda$1.accept 22E09C читает secondsToSleep при активном отсчёте без forcePowerOff, затем переходит к return (+24 → +3C). Само чтение не доказывает запуск таймера интерфейса.

После [подготовки листингов](reproduce.md) выполнить из корня:

```bash
python tools/check_power_fields.py "$work"
```

Скрипт сверяет отпечаток девяти инструкций ByteUtil, наличие маркеров в обработчике и перебирает входы математической модели. Результат 512 различных выходов, 512 совпадений с u16be. Связь ветвей установлена чтением листинга вручную. Это не исполнение DEX. В будущей пассивной трассе сопоставлять произвольные переходы секунд с монотонным временем, особенно переход 01 00 → 00 FF, если он встретится.

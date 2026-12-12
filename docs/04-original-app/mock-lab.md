# Виртуальное устройство и диагностические пути · 12.12.2026

**CONFIRMED в Android S28–S30.** Все изученные прикладные классы находятся в classes2.dex. Основные смещения — code_off в hex. Столбцы идут по versionCode. [Хеши](evidence.json) и [получение листингов](reproduce.md).

| Метод | 407108 | 653605 | 1362323 |
|---|---:|---:|---:|
| DeviceManager$Headset.<init> | 2069e8 | 20e81c | 20be00 |
| AirohaLinkFactory.getInstance | 23c8b8 | 254f7c | 242a70 |
| MockAirohaLink.handleIncomingAirohaCommand | 24130c | 25c138 | 2474c4 |
| MockAirohaLink.setAudioMode | 241860 | 25c6dc | 247a18 |
| HumanAirohaLink.setAudioMode | 240cdc | 25b780 | 246e94 |
| MainActivityViewModel.openSettings | 21fb80 | 23392c | 2250c4 |
| MainActivity$onSettingsClickListener$1.onClick | 21da6c | 231608 | 222fb0 |

## Где разрывается цепочка

1. Конструктор Headset сравнивает getMacAddress() переданного RxBleDevice с адресом FakeRxBleDevice.INVISIBLE_MOCK_DEVICE. Вызов фабрики +A8/+C0/+A8. Равенство выбирает singleton MockAirohaLink, иначе создаётся HumanAirohaLink. Сравнение само по себе не создаёт виртуального устройства. Не подменять адрес реального устройства.
2. В S29 FakeRxBleDevice.<clinit> 259e9c задаёт Virtual-Headphones, фиктивный адрес AA:BB:CC:DD:EE:FF, RSSI 60, заглушки Scan Record и Data. Два сервиса, Airoha Notify/Write и Human ReadWrite. Источник уведомлений — общий BehaviorProcessor. createScanResultFromDevice 259e60 формирует синтетический результат. Наличие фабрики не доказывает показ в сканере.
3. В S29 sendCommandData 25c44c+90 выбирает Human ReadWrite. Унаследованный AirohaLinkImpl.write 2560ac+18 пропускает запись без rxBleConnection, иначе вызывает writeCharacteristic. Для ответа sendReturnData 25c5fc+4c вызывает onNext. Между этими сторонами не найден вызов частного handleIncomingAirohaCommand. Индекс прямых вызовов по 3200 листингам Human/Airoha даёт ноль и для createScanResultFromDevice. Имя обработчика среди всех DEX встречается только в classes2.dex. Рефлексия и динамические вызовы отдельно не исключены.
4. Mock не изолирует OTA. В S29 методы BSAM 25be9c…25bed8, LSAM 25c258…25c280, prepareOTAAirohaDevice 25c2c4 и xsamOTASendNewFirmwareData 25c82c сразу возвращаются. При отсутствии link AirohaOTAOperation вызывает фабрику с false (+50…+52). Использовать только изолированный стенд без радиоканала и сети.

## Эксперимент над инструкциями

`python tools/probe_mock.py "$APK" "$LISTING_DIR"` для каждой пары из [руководства](reproduce.md). Ограниченный интерпретатор исполняет ветвления и массивы из листингов до sendReturnCommand или sendCommand. Для S29 извлекает packed-switch из DEX по code_off + 16 + F0, цели D6, B6, 92, 82, 62, EC, порядок имён проверяет по MockAirohaLink$1. В крайних сборках сравнения числовые. Заглушки заменяют парсер входа, enum, getters, лог и транспорт. Состояние ассистента начинается с 0 согласно 25be74. Android, Rx, заголовок пакета и взаимодействие с ОС не исполнялись.

| Последовательность, hex ID | Результат на уровне payload во всех трёх |
|---|---|
| 0100, 0101 | один байт 75 десятичное, затем HEADPHONES=3 |
| 010E, 010F(1), 010E, 010F(2), 010E | 0, пусто, 1, пусто, 2 |
| 0116 | пустой ответ |
| 0104, 7015 | ответ отсутствует. Для 0104 переход сразу к возврату, для 7015 неизвестная команда |

**Важное несовпадение.** battery и firmware в human.py отвергли 0100 и 0116 во всех трёх опытах. BatteryLevels 256fc0 ожидает пару или обращается к индексам 4 и 9, DeviceFirmwareVersion 259674 использует многобайтовый формат. Не дополнять недостающие поля нулями. Это проверка совместимости данных, не наблюдение сбоя приложения.

Отдельные 36 опытов над двумя setter в трёх APK. HEADPHONES даёт один байт 03 в обоих путях. Для FADE с аргументами −1, 0, 127, 255, 256 mock формирует 08 плюс соответственно 0, 0, 127, 255, 0. Выход за границы заменяется нулём. Рабочий setter всегда даёт только 08. fromBytes 25663c+2A в S29 читает второй байт FADE в обратном направлении. Передача второго байта устройству не проверялась. Это не шкала громкости и не доказательство регулируемого Blend на железе.

## Почему не видно инженерного меню

MainActivity.onCreate в S29 (234538+224…242, +2DE…2E2) добавляет developer_click_textview к обработчику. Его ID в трёх сборках 2131361992 / 2131362001 / 2131361986. onClick +EA…11A открывает DevSettingsActivity. Однако openSettings +04 устанавливает видимость панели 0, +10…14 задаёт developerSettingsVisibility=8 (GONE, S40). В S29 свойство уведомляет binding (231d00), ActivityMainBindingImpl.executeBindings +128 и +30A…30E передаёт значение в setVisibility. По одному прямому вызову setter в каждой сборке. Штатный способ сделать пункт видимым не найден.

- S29 onSendFakeKeywordButtonClicked 240ff8 передаёт KeywordEvt с байтом 01 прямо в DeviceManager.handleNotification. Это отдельная точка тестирования без BLE. onBatterySocButtonClicked 240c44 обращается к getBatteryLevels. Не путать локальное событие с обращением к устройству.
- В S29 MmiPacketDispatcher.afterActiveCmdActions 2655e0 обслуживает F0, afterIndSoliActions 265630 копирует шесть байт с позиции 5 для F0, F5 только журналирует. OnAirohaMmiEventListener имеет лишь два callback версии. В этом пути нет обработчиков объявленных E3/E4/FA для PEQ. Поискать их в будущих пассивных трассах SPP отдельно от BLE. [Другие следы DSP и микрофонов](android.md).
- В S29 DeviceManager.handleNotification +2C4…2DC преобразует состояние NFMI через fromID. FirmwareManager$1.accept 2129b0+42…4A при InRange сбрасывает флаг showResetPinDialog. Это наблюдаемая логика подсказки, не доказательство успешной межчашечной доставки.

## Следующий офлайн-опыт

В Android-стенде без сети и радио создать объект FakeRxBleDevice внутри тестового процесса, проверить выбор фабрики и подписку до первого события. Сначала зафиксировать отсутствие автоматического ответа, затем сравнить с явным тестовым мостом write → dispatch → notify. Разделить режимы точного повтора и синтетически корректных длин. Проверять утечку состояния singleton и повтор последнего события между сессиями. Внешний GATT-сервер сам по себе не активирует этот мост. Работоспособность неизменённого APK с виртуальным периферийным устройством остаётся UNVERIFIED.

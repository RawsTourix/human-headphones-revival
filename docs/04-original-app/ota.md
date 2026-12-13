# OTA в 653605 · от регистрации до сравнения bootcode

**CONFIRMED, статический анализ S29 от 2026-12-12.** Все адреса методов — code_off в classes2.dex. Исследованы локальные данные. Клиент не запускался с реальным аккаунтом, запросы на регистрацию, соединение с IoT Hub и радиообмен не выполнялись. Это описание для анализа сохранённых файлов и трасс. Не запускать оригинальное обновление как способ сделать резервную копию.

## Что удалось получить

| Артефакт | Происхождение и значение |
|---|---|
| res/raw/airoha_bootcode.bin | 8192 байта, SHA-256 `9f069ec8afdbe122b8e13704afc0f44e69abccdd71ab3c4be1446e8c00aec736`. Ресурс подписанного APK, эталон для сравнения. |
| res/raw/readme.txt | Указаны 03/24/2019 и Dropbox, относительный путь FW/Release/device/post_ev3_build/individual_contributors/…/AirohaBootcode.bin. Это внутренняя ссылка на происхождение, публичного URL нет. Дата относится к заметке. |
| airoha.bins, bsam.bins, lsam.bins | Локальные имена BinType.getFileName. Внутри трёх ZIP эти образы не обнаружены. Строка update.bin — исходное значение поля библиотеки, переопределяется в stepStartOTA. |

У эталона 721 нулевой байт, 406 байт FF, 32 различных блока по 256, эмпирическая энтропия 6,8542 бита/байт. Первые два 32-битных слова при чтении BE равны 008018D6 и 008018C0, по 0C и 28 — 00803100 и 00803000. **HYPOTHESIS** — адресные поля. Эти числа не устанавливают ISA, базовый адрес, шифрование или назначение точек входа. Размер соответствует области сравнения в ACL_1_READ_BOOTCODE. Ресурс не содержит доказанной копии полного ПО чашки или её калибровок.

## Где искать оригинальные образы

1. **Приоритет — существующий экспорт данных приложения S29**, разрешённая резервная копия или устройство с сохранившейся установкой. Не очищать данные и не запускать повторную загрузку. DataModule.provideSharedPreferences (0x208c00) разрешает ресурс 0x7f1202bc в Human Shared Prefs. В shared_prefs/Human Shared Prefs.xml искать ключ SHARED_PREFS_FIRMWARE_INFO (provideFirmware 0x208c78, PreferenceGsonConverter). FirmwareInfo содержит versionName, releaseNotes, status и bins. Каждый Bin содержит type, url, status. В files/ проверять три .bins и airoha.bootcode. Временный device.bootcode обычно удаляется. В манифестах всех трёх сборок allowBackup=true вместе с fullBackupContent=false. Не предполагать, что штатная облачная копия содержит файлы. Сохранность конкретной установки не подтверждена. [Инструмент](reproduce.md) выводит количество URL без их содержимого. URL могут содержать секреты или истечь.
2. **Исторический путь получения.** ApiModule.&lt;clinit&gt; +002c задаёт HTTPS mapps.humanheadphones.com (две завершающие позиции пробела после слеша до HttpUrl.parse). provideOTARemoteRetrofit 0x20a314 и POST api/registration/device из аннотации OTARemoteService.registerDevice. Запрос RegisterDeviceRequest.serialNumber, ответ RegisterDeviceResponse.deviceId и connectionString. OTAController.start 0x224d60 берёт первые 13 символов значения Creator. Входы — MainActivity и OTAService. Это не статическая ссылка на прошивку.
3. IoTBackend.&lt;init&gt; 0x224148 выбирает MQTT. В subscribeIoTNotifications$1.invokeSuspend 0x223b3c видны registerDevice +0112, getConnectionString +017e, Azure DeviceClient.open +0272, startDeviceTwin +0296, ключ fw +031c, subscribeToTwinDesiredProperties +035e. Свойство сообщает ссылки. Один URL регистрации недостаточен для восстановления файлов.
4. Поиск по mapps, именам образов и versionCode не дал проверяемой открытой копии. Страница APKPure и индекс Wayback по mapps через доступный веб-интерфейс не открылись. **UNVERIFIED** — работоспособность сервиса и наличие архивных снимков. Для следующего поиска нужны сохранённые URL из prefs или старый экспорт desired properties. Сравнить SHA-256 образцов разных владельцев с согласия владельцев, хранить только обезличенные метаданные. Ссылки и ключи из приватных данных не публиковать.

## Манифест, кэш и проверки

OTAController$start$1$onPropertyChanged$1.invokeSuspend (0x224698) разбирает JSON значения свойства. Наблюдаемые поля — version_number, release_note и пары X_firmware_file, X_firmware_file_md5_checksum для X = airoha, bsam, lsam. Названия полей установлены по Gson.get. Фактического сообщения сервера нет.

- В +01be…+0264 приложение получает строки MD5 и проверяет их на null. Регистры затем переиспользуются. В +0348 конструируется Bin без MD5. В проверенной цепочке загрузки сравнение MD5 с содержимым не обнаружено. Это не вывод о проверках внутри устройства.
- FirmwareManager.isNewFirmware → VersionUtil.isVersionGreater. В VersionUtil.getBinsToDownload 0x2542c4 при пяти или менее сегментах новой версии возвращается пустой список. В основной ветви после разбора версии в список добавляются AIROHA, BSAM и LSAM (+0094…+00ac). Отдельного NXP в BinType нет, хотя его версия читается. FirmwareRepositoryImpl.prepareFirmware 0x21b1c8 учитывает статус и существование файла, обходит URL, запрашивает размеры, скачивает и вызывает prepareAirohaBootcode 0x21b098.
- FileDownloadWorker.getFileSize 0x2236fc строит запрос OkHttp и читает contentLength. start 0x22352c удаляет предыдущий локальный файл, открывает body, переносит данные через Okio в filesDir, проверяет fileExists. В этом методе не найден вызов isSuccessful или сравнение хеша. Проверять размер, структуру и происхождение независимо.
- В DeviceSettingsActivity$onCreate$8.onClick экран OTA открывается при isNewFwExists. Статусы LATEST, READY_TO_DOWNLOAD, DOWNLOADING, READY_TO_INSTALL, INSTALLING, INSTALL_ERROR. В OTAUpdateActivityViewModel.onDownloadUpdate 0x235f34 при переходе к установке ниже 30% выводится сообщение, 30–50% без питания вызывают диалог, иначе showReadyToInstall. В конструкторе deviceReadyForInstall=true, в конце updateDeviceState 0x236548 принудительно записывается OnCharger. Поэтому макет из S02 не доказывает работающую блокировку по зарядке чашек в этом APK.

## Обе чашки

FirmwareManager.fullInstall 0x2142bc начинает с Creator. Перегрузка 0x214314 запускает installAiroha, успешные callbacks fullInstall$2 и $2$1 вызывают installBsam и installLsam, $2$1$1 завершает этап. fullInstall$1 выбирает Joiner и повторяет цепочку, $1$1 вызывает onOTASuccess. Итого шесть логических операций. DevSettingsActivity.initOta и installFirmware$1 содержат отдельный выбор компонента. Вызов getJoinerMacAddress 0x213ba8 использует renameJoinerAndGetMacAddress, возможен диалог сброса PIN. Изменение имени или pairing не является пассивным наблюдением.

DeviceManager.renameJoinerAndGetMacAddress (0x210a18) перемешивает A–Z, берёт два разных символа и передаёт их в setJoinerBleName → sendJoinerBleNameCommand (7050). После паузы ищет имя HL с этим суффиксом. getJoinerMacAddressByName задаёт 60 секунд, callback 0x20f964 сравнивает имя, останавливает поиск и возвращает адрес. Это объясняет, почему пассивный наблюдатель может видеть меняющееся имя второй чашки. Такая смена не проверена на железе.

**Ошибки.** В OTAOperation и его корутинах есть getRetryCount, CountDownLatch, withTimeout, ветвь без тайм-аута и BLE reconnect. В FirmwareManager.handleOTAError 0x21433c видны stopScan и INSTALL_ERROR. onOTAFinished останавливает сервис, меняет Classic auto-off и отключает BLE. onOTASuccess ставит LATEST. Нет доказательств атомарного обновления, отката всех трёх компонентов или синхронного восстановления двух чашек.

## Airoha по Bluetooth Classic

- AirohaOTAOperation.stepStartOTA 0x220c50 подставляет airoha.bootcode и airoha.bins, преобразует префикс BLE-адреса FF:B3:F6 в 5C:B3:F6. Для Creator получает proxy профиля 1 и ищет совпадающий подключённый адрес, для Joiner — getRemoteDevice. В flash$1$1 есть createBond для Joiner. Это эвристика клиента, не универсальный закон адресации.
- HumanAirohaLink.setBLTDevice 0x25b7d8 и createRfcomm 0x25a884 открывают RFCOMM через UUID 00000000-0000-0000-0099-AABBCCDDEEFF. В onAirohaSppStateListener$1.onConnected запускается startOTA → syncFwVer → getFwVersion (MMI GET_FW_VERSION, OCF F0, OGF 48). Не путать с BLE 0116. MmiPacketDispatcher и AclPacketDispatcher различают семейства. Названия AIROHA_1520 в библиотеке не идентифицируют кристалл. Совместимость с RACE [S18] и другим форматом FOTA [S19] не установлена.
- AirohaOtaFlowMgr.startOTAafterSyncFwVer (0x260114) связывает inquiry → чтение bootcode → internal/external init → config register → unlock → соответствующие erase и program. Ветка версии с несовпадающими major/minor ведёт к onOtaInvalidOEM, более старые build/rev к alertAndWait. Оба callback в AirohaOTAOperation передают failure с TODO_NOT_DEFINED_YET. На onOtaComplete вызывается applyOTA, далее задержка 2 с, disconnectSocket, ещё 1 с и disconnectBLE. cancelOTA в менеджере не гарантирует восстановление.
- **Самая важная граница для чтения.** ACL_0_INQUIRY.parsePacket (0x260554) читает status[9] и flashType[10], FlashType.INTERNAL=0, EXTERNAL=1. У ACL_1_READ_BOOTCODE (0x26085c) startAddr=0, endAddr=8191. В getCommand (0x260728) массив 12 байт, префикс 02 00 0F, длина 07 00, OCF 09, группа ACL_OGF.getAclVcmd, затем 24-битный адрес BE и 16-битная длина BE 256. Converter возвращает LE, байты перекладываются в обратном порядке. В ACL_OGF начальное значение 04, changeOGF знает 04/05, вызов смены группы в проверенном пути не найден.
- isReadCmd сверяет позиции 5 и 6, parsePacket проверяет нулевой статус [7]. handleResp 0x2608d8 дописывает ответ с [11] до конца в files/device.bootcode и продвигается на 256. Ожидаются 32 успешных блока. При ошибках есть порог retryCnt 5. FileUtils.contentEquals (+0180) сравнивает с эталоном, при совпадении выбирается продолжение по типу Flash, иначе READ BOOTCODE FAIL. Временный файл удаляется (+01f2). **Не запускать общий startOTA для чтения** — успех автоматически готовит следующие изменяющие операции. Нужны отдельно проверенный пассивный разбор трассы и физически проверенная граница области. Чтение произвольной RAM, доступ к калибровкам, полный дамп и восстановление не показаны.

Поля READ_ANY_REG_PART2 (70FE) и READ_WRITE_ANY_REG (70FF) в CommonDefines S28–S30 не задают адресное пространство, права, длину или формат ответа. Они не доказывают доступ к RAM. Для резервирования потребуются отдельные неизменённые копии обеих чашек, повторное чтение стабильных областей, раздельный учёт калибровок и подтверждение восстановления.

## Формат Airoha, восстановленный по потребителю

**CONFIRMED в коде, UNVERIFIED на реальном .bins.** isCheckFwVersionSupported 0x25fbb8 читает 257 байт, проверяет ASCII AIROHA в [0:6]. При наличии признака getBinFwVersion 0x25fcac копирует [7:13]. FirmwareVersion.&lt;init&gt; 0x264808 с флагом true и Converter.BytesToU16 дают major u8, minor u8, build u16le, rev u16le. Назначение [6] неизвестно. Без признака код допускает иной путь без пропуска заголовка, наш анализатор его не принимает.

Оба ACL_5_*_PROGRAM.prepareCmdList (internal 0x263fa4, external 0x263474) при наличии заголовка пропускают otaPageNum=1 запись. Далее по 257 байт. Если байты 1…256 все FF, данные страницы пропускаются, адрес шагает на 256. Внутренний пакет — 267 байт, запись начинается с 10. Внешний — 268, первый байт записи попадает в 7, позиции 9–11 под адрес, данные с 12. Значение первого байта пока неизвестно. Наличие класса CRC8 без выявленного вызова не доказывает CRC страницы. В prepareInitData 0x264138 есть варианты 16M/32M со стартом 0x100000/0x200000. Это варианты SDK, не карта памяти Human. Аналогично список FM25Q08A, GD25Q*, MX25* в ota.flash не определяет установленную микросхему.

## BSAM и LSAM по BLE

AtmelOTAOperation.generateOperationSteps 0x222bac создаёт 12 шагов. Проверка BLE → reset → чтение текущей версии → задержка сна → переход в загрузчик → запрос версии загрузчика → размер полезной части → стирание → передача → повторное чтение версии → reset → отчёт. Между шагами есть повторные подключения. Запрос версии сам по себе не доказывает проверку минимально допустимой версии.

| Назначение | BSAM | LSAM |
|---|---|---|
| Переход, запрос размера, стирание | 701C, 0103, F099 | D010, 013F, B09E |
| Передача | F09B | B09B |
| События завершения стирания / обновления | 3023 / 3024 | 3020 / 3022 |

Оба getBootloaderVersion вызывают bsamOTAGetBootloaderVersion (F098). BSAM.receiveResponse делегирует базовому методу, LSAM в своём override только пишет лог. Не подменять реальный путь симметричной схемой по названиям. В BSAM есть запрос 0126 и AtmelFirmwareState BOOTLOADER/A/B/Unknown (0/1/2/30). Переключение резервного банка и возможность отката не доказаны. Названия TOUCH_* связывают LSAM с сенсорной подсистемой, физическое распределение контроллеров требует проверки.

BSAMOTAOperation.updateFirmware 0x223194 и LSAMOTAOperation.updateFirmware 0x224238 берут readBytes из filesDir. sendNewFirmwareData 0x222f60 начинает с номера 0. В замыкании sendData$1.invoke 0x221f58 кадр — u16be ID, флаг 05 либо 0D для последнего, u16be номер, данные без дополнения, u16be сумма беззнаковых байтов данных по модулю 65536. При точной кратности последний полный блок уже имеет 0D. Ширина запрашивается у устройства. В handleBootloaderCommandResponse 0x211424 F09B передаёт полный пакет, B09B — payload в sendXSAMOTAPacketResult. Подписчик sendNewFirmwareData$1.accept сдвигает позицию и номер, вызывает отправку следующего блока. Флаг final выставляется ещё при нарезке. Ожидание в +0120…+012c не доказывает получения подтверждения последней записи. См. [64 проверки упаковщика](reproduce.md).

## Сопоставление Flash ID с bootcode

[Flash Architecture v1](../06-firmware/flash-architecture.md) — DEX offsets, девять ID, отличие lookup по двум полям от точного классификатора и два расчёта адресов. Это статический анализ сохранённых данных, не инструкция выполнения OTA.

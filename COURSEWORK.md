# SmartVR — демонстрация курсача

## Запуск приложения

Из корня репозитория:

```powershell
python -m pip install -r requirements.txt
python src/app/main.py
```

База данных уже лежит в src/app/data/SmartVR.db. Миграция не нужна.
Сделайте копию БД перед демонстрацией удаления записей.

## Что показывать

1. Devices: добавить контроллер с уникальным UID, изменить название, обновить таблицу.
2. Setups: создать конфигурацию, в разделе «Состав» указать её ID и ID устройства, назначить роль.
3. Calibration: ввести параметры калибровки для устройства, входящего в конфигурацию. Это CRUD записей, а не алгоритм автоматической калибровки.
4. Sessions: создать сессию, изменить ACTIVE на FINISHED, посмотреть историю.
5. Dashboard: включить «Демонстрационные данные», чтобы проверить интерфейс без железа. Реальные данные поступают через COM-порт ESP32-C3.

Telemetry и InputEvent отображают сохранённые записи, но автоматической записи реального потока ещё нет.

## C++ / PlatformIO

Обе прошивки — отдельные проекты PlatformIO. Внутренний фреймворк ESP-IDF 5.5.3 (espressif32@6.13.0) устанавливается автоматически самим PlatformIO; отдельное расширение ESP-IDF и ручная настройка SDK не нужны. CMakeLists.txt остаются частью сборки.

В VS Code с PlatformIO откройте нужную папку через PlatformIO Home → Open Project:
- src/firmware/controller — ESP32-WROOM-32 DevKit (esp32dev).
- src/firmware/receiver — ESP32-C3 SuperMini (esp32-c3-devkitm-1, совместимая конфигурация платы).

Контроллеры: GY-BMI160 по I2C:
- 3V3 -> VCC, GND -> GND
- GPIO21 -> SDA, GPIO22 -> SCL

Оба контроллера получают одну и ту же прошивку. Приёмник определяет их по MAC-адресу.

В PlatformIO Project Tasks используйте Build, Upload и Monitor. Или из корня репозитория в терминале PlatformIO:

```powershell
pio run -d src/firmware/controller
pio run -d src/firmware/controller -t upload
pio device monitor -d src/firmware/controller
```

Приёмник:

```powershell
pio run -d src/firmware/receiver
pio run -d src/firmware/receiver -t upload
pio device monitor -d src/firmware/receiver
```

Если подключено несколько плат, укажите нужный COM-порт с помощью --upload-port COM4 для загрузки или --port COM4 для монитора (COM4 — пример). Для ESP32-C3 используется встроенный USB Serial/JTAG; при необходимости переведите плату в режим загрузки кнопками BOOT и RESET. Закройте монитор PlatformIO перед подключением порта из Dashboard.

Контроллер считывает акселерометр и гироскоп BMI160, передаёт бинарный Packet через ESP-NOW на канале 1 примерно 20 раз в секунду. Приёмник переносит обработку пакетов из Wi-Fi callback в очередь FreeRTOS и выводит JSON-строки с префиксом SMARTVR через USB Serial/JTAG. Время в пакете — от запуска контроллера; оно не синхронизировано между контроллерами.

На этом этапе радио работает в broadcast-режиме без шифрования и адресного сопряжения. RadioPairing в БД — только сведения о сопряжении. Ориентация, позиционный трекинг, кнопки, автоматическая калибровка и сохранение live-телеметрии в БД ещё не реализованы.

## MQTT (необязательно)

Запустить Mosquitto на ПК с локальным слушателем (по умолчанию localhost:1883).
В отдельном терминале:

```powershell
mosquitto_sub -h localhost -p 1883 -t "smartvr/telemetry/#" -v
```

В Settings указать адрес/порт, сохранить, в Dashboard включить публикацию MQTT.
Можно использовать демо-режим: его пакеты содержат simulated=true и UID DEMO-IMU. MQTT только публикует данные, не заменяет ESP-NOW и USB. При выключенном брокере CRUD и USB остаются доступны. Настройки брокера применяются после выключения и повторного включения публикации.

## Проверка CRUD

```powershell
python -m unittest discover -s tests -v
```

Тест работает на временной копии существующей БД, не меняет оригинал.

## Структура кода

- data/database.py — подключение SQLite, контроль внешних ключей.
- data/repos/TableRepo.py — getAll/create/update/delete; параметры SQL передаются отдельно от значений.
- data/repos/DevicesRepo.py, SessionsRepo.py — репозитории конкретных сущностей; время завершения сессии.
- ui/pages/RecordPage.py — таблица, диалог ввода, обработчики CRUD.
- Devices, Setups, Calibration, Sessions — поля и правила отображения для конкретных таблиц.
- Dashboard.py — чтение Serial, отображение IMU, демо-режим и необязательная публикация MQTT.
- Settings.py — адрес и порт брокера (QSettings).
- common/Packet.hpp — формат бинарного пакета, common/Radio.hpp — запуск ESP-NOW.
- controller/main/main.cpp — I2C, BMI160 и отправка пакетов.
- receiver/main/main.cpp — приём пакетов, очередь и вывод JSON.

Перед показом требуется проверить запуск GUI, сборку PlatformIO и реальную связь на железе.

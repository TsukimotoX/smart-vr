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

## C++ / ESP-IDF

Проекты рассчитаны на ESP-IDF 5.x (рекомендуемая версия для первой сборки — 5.4/5.5). Нужен ESP-IDF Terminal.

Контроллеры: ESP32-WROOM-32 DevKit, GY-BMI160 по I2C:
- 3V3 -> VCC, GND -> GND
- GPIO21 -> SDA, GPIO22 -> SCL

Оба контроллера получают одну и ту же прошивку. Приёмник определяет их по MAC-адресу.

```powershell
cd src/firmware/controller
idf.py set-target esp32
idf.py build
idf.py -p COM5 flash monitor
```

Приёмник ESP32-C3 SuperMini (из корня репозитория):

```powershell
cd src/firmware/receiver
idf.py set-target esp32c3
idf.py build
idf.py -p COM6 flash monitor
```

COM5/COM6 — примеры, используйте реальные порты. Закройте idf.py monitor перед подключением порта из Dashboard.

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

Перед показом требуется проверить запуск GUI, сборку ESP-IDF и реальную связь на железе.

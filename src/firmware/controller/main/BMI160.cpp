#include "BMI160.hpp"

#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

bool BMI160::initSPI() {
    if (device != nullptr) return true;

    spi_bus_config_t bus = {};

    bus.mosi_io_num = 2;
    bus.miso_io_num = 16;
    bus.sclk_io_num = 15;

    bus.quadwp_io_num = -1;
    bus.quadhd_io_num = -1;
    bus.data4_io_num = -1;
    bus.data5_io_num = -1;
    bus.data6_io_num = -1;
    bus.data7_io_num = -1;

    if (spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_DISABLED) != ESP_OK) return false;
    spi_device_interface_config_t config = {};

    config.clock_speed_hz = 100000;
    config.mode = 0;
    config.spics_io_num = 4;
    config.queue_size = 1;

    if (spi_bus_add_device(SPI2_HOST, &config, &device) != ESP_OK) {
        spi_bus_free(SPI2_HOST);
        device = nullptr;
        return false;
    }

    return true;
}

bool BMI160::readRegister(uint8_t address, uint8_t* data, size_t size){
    if (device == nullptr || size > 12) return false;
    uint8_t tx[13] = {};
    uint8_t rx[13] = {};
    tx[0] = address + 0x80; // протокол требует +0x80 для чтения

    spi_transaction_t transaction = {};

    transaction.length = (size + 1) * 8;
    transaction.tx_buffer = tx;
    transaction.rx_buffer = rx;

    if (spi_device_polling_transmit(device, &transaction) != ESP_OK) return false;

    for (size_t i = 0; i < size; i++)
        data[i] = rx[i + 1];

    return true;
}

bool BMI160::writeRegister(uint8_t address, uint8_t value) {
    if (device == nullptr) return false;
    uint8_t tx[2] = {address, value};

    spi_transaction_t transaction = {};
    transaction.length = 16;
    transaction.tx_buffer = tx;

    if (spi_device_polling_transmit(device, &transaction) != ESP_OK) return false;
    vTaskDelay(pdMS_TO_TICKS(20));

    return true;
}

bool BMI160::init() {
    ready = false;
    if (!initSPI()) return false;

    vTaskDelay(pdMS_TO_TICKS(100));
    uint8_t chipId = 0;
    uint8_t dummy = 0;
    readRegister(0x7F, &dummy, 1);

    if (!readRegister(0x00, &chipId, 1) || chipId != 0xD1) {
        ESP_LOGW("BMI160", "Sensor not detected: 0x%02X", chipId);
        return false;
    }

    if (!writeRegister(0x7E, 0x11)) return false; // Включение акселерометра
    if (!writeRegister(0x7E, 0x15)) return false; // Включение гироскопа
    vTaskDelay(pdMS_TO_TICKS(100));
    if (!writeRegister(0x40, 0x28)) return false; // Акселерометр на 100 Гц
    if (!writeRegister(0x41, 0x03)) return false; // Диапазон +-2g
    if (!writeRegister(0x42, 0x28)) return false; // Гироскоп на 100 Гц
    if (!writeRegister(0x43, 0x03)) return false; // Диапазон +-250 градусов за секунду

    uint8_t status = 0;
    if (!readRegister(0x03, &status, 1) || status != 0x14) return false; // проверка режима питания датчиков
    ready = true;

    ESP_LOGI("BMI160", "Sensor initialized");
    return true;
}

int16_t BMI160::readInt16(const uint8_t* data) {
    // bmi возвращает два байта, младший и старший. переводим число на положеное место
    return static_cast<int16_t>(data[0] + data[1] * 256);
}

bool BMI160::read(int16_t accel[3], int16_t gyro[3]) {
    if (!ready) return false;

    uint8_t chipId = 0;
    uint8_t status = 0;
    uint8_t data[12] = {};

    if (!readRegister(0x00, &chipId, 1) || chipId != 0xD1 ||
        !readRegister(0x03, &status, 1) || status != 0x14 || 
        !readRegister(0x0C, data, sizeof(data))) 
    {
        ready = false;
        return false;
    }

    for (int i = 0; i < 3; i++) {
        gyro[i] = readInt16(&data[i * 2]);
        accel[i] = readInt16(&data[6 + i * 2]);
    }

    return true;
}
#pragma once

#include <cstdint>
#include <cstddef>

#include "driver/spi_master.h"

class BMI160 {
public:
    bool init();
    bool read(int16_t accel[3], int16_t gyro[3]);

private:
    spi_device_handle_t device = nullptr;
    bool ready = false;

    bool initSPI();

    bool readRegister(uint8_t address, uint8_t* data, size_t size);
    bool writeRegister(uint8_t address, uint8_t value);

    int16_t readInt16(const uint8_t* data);
};
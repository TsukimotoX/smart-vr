#pragma once

#include <cstdint>
#include <cstddef>

struct Packet {
    uint32_t signature = 0x53565231; // "SVR1"
    uint8_t version = 1;
    char firmwareVersion[16] = "0.1.0";
    bool imuReady = false;

    uint32_t sequence = 0;
    uint64_t timestampUs = 0;

    int16_t accel[3] = {};
    int16_t gyro[3] = {};

    bool buttons[2] = {};
};

// проверка чтобы размер был байтов при компиляции точный
static_assert(sizeof(Packet) == 56);
static_assert(offsetof(Packet, accel) == 40);
static_assert(offsetof(Packet, firmwareVersion) == 5);
#pragma once

#include <stdint.h>

static constexpr uint32_t PACKET_MAGIC = 0x53565231;
static constexpr uint8_t RADIO_CHANNEL = 1;

#pragma pack(push, 1)
struct Packet
{
    uint32_t magic;
    uint32_t sequence;
    uint64_t timestampUs;
    int16_t accel[3];
    int16_t gyro[3];
};
#pragma pack(pop)

static_assert(sizeof(Packet) == 28, "Unexpected SmartVR packet size");

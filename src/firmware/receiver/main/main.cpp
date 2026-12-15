#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"

#include "Packet.hpp"
#include "Radio.hpp"

static constexpr char TAG[] = "SmartVR";
static constexpr float ACCEL_SCALE = 9.80665f / 16384.0f;
static constexpr float GYRO_SCALE = 250.0f * 3.14159265f / (180.0f * 32768.0f);

struct ReceivedPacket
{
    uint8_t mac[6];
    Packet packet;
};

static QueueHandle_t packets = nullptr;

static void receivePacket(const esp_now_recv_info_t* info, const uint8_t* data, int length)
{
    if (length != sizeof(Packet))
        return;

    ReceivedPacket received = {};
    memcpy(received.mac, info->src_addr, sizeof(received.mac));
    memcpy(&received.packet, data, sizeof(Packet));

    if (received.packet.magic != PACKET_MAGIC)
        return;

    xQueueSend(packets, &received, 0);
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "SmartVR Receiver started!");

    packets = xQueueCreate(32, sizeof(ReceivedPacket));

    if (packets == nullptr)
        ESP_ERROR_CHECK(ESP_ERR_NO_MEM);

    initRadio();

    ESP_ERROR_CHECK(esp_now_register_recv_cb(receivePacket));

    ReceivedPacket received;

    while (true)
    {
        if (xQueueReceive(packets, &received, portMAX_DELAY) != pdTRUE)
            continue;

        const Packet& packet = received.packet;
        const uint8_t* mac = received.mac;

        printf(
            "SMARTVR {\"uid\":\"%02X%02X%02X%02X%02X%02X\","
            "\"sequence\":%" PRIu32 ",\"timestamp_us\":%" PRIu64 ","
            "\"accel\":[%.5f,%.5f,%.5f],\"gyro\":[%.5f,%.5f,%.5f]}\n",
            (unsigned)mac[0], (unsigned)mac[1], (unsigned)mac[2],
            (unsigned)mac[3], (unsigned)mac[4], (unsigned)mac[5],
            packet.sequence, packet.timestampUs,
            packet.accel[0] * ACCEL_SCALE, packet.accel[1] * ACCEL_SCALE,
            packet.accel[2] * ACCEL_SCALE,
            packet.gyro[0] * GYRO_SCALE, packet.gyro[1] * GYRO_SCALE,
            packet.gyro[2] * GYRO_SCALE
        );

        fflush(stdout);
    }
}

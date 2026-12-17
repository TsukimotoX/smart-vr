#include "Receiver.hpp"

#include <cstdio>
#include <cstring>
#include <algorithm>
#include <cinttypes>
#include <print>

#include "esp_wifi.h"
#include "esp_timer.h"
#include "esp_log.h"

QueueHandle_t Receiver::packets = nullptr;

bool Receiver::init() {
    packets = xQueueCreate(32, sizeof(ReceivedPacket));
    if (packets == nullptr)
        return false;

    radio.init();

    if (esp_wifi_get_mac(WIFI_IF_STA, receiverMac) != ESP_OK)
        return false;
    if (radio.setReceiveCallback(receivePacket) != ESP_OK)
        return false;

    ESP_LOGI("Receiver", "Receiver initialized");

    return true;
}

void Receiver::receivePacket(const esp_now_recv_info_t* info, const uint8_t* data, int length){
    if (info == nullptr || data == nullptr) return;
    if (length != sizeof(Packet)) return;
    if (data[offsetof(Packet, imuReady)] > 1 ||
        data[offsetof(Packet, buttons)] > 1 ||
        data[offsetof(Packet, buttons) + 1] > 1)
        return;

    ReceivedPacket received;
    std::memcpy(received.mac, info->src_addr, 6);
    std::memcpy(&received.packet, data, sizeof(Packet));

    if (received.packet.signature != 0x53565231) return;
    if (received.packet.version != 1) return;
    if (info->rx_ctrl != nullptr) received.rssi = info->rx_ctrl->rssi;

    xQueueSend(packets, &received, 0);
}

void Receiver::printPacket(const ReceivedPacket& received) {
    const Packet& packet = received.packet;
    const uint8_t* mac = received.mac;

    const float accelScale = 9.80665f / 16384.0f; // м/с^2
    const float gyroScale = 250.0f * 3.14159265f / (180.0f * 32768.0f); // рад/с

    char firmware[17] = {};

    std::memcpy(firmware, packet.firmwareVersion, 16);

    for (int i = 0; i < 16 && firmware[i] != '\0'; i++) {
        if (firmware[i] < 32 || firmware[i] > 126 || firmware[i] == '"' || firmware[i] == '\\')
            firmware[i] = '?';
    }

    std::println( R"(SMARTVR {{"uid":"{:02X}{:02X}{:02X}{:02X}{:02X}{:02X}","firmware_version":"{}","sequence":{},"timestamp_us":{},"rssi":{},"imu_ready":{},"accel":[{:.5f},{:.5f},{:.5f}],"gyro":[{:.5f},{:.5f},{:.5f}],"buttons":[{},{}]}})",
        mac[0], mac[1], mac[2], mac[3], mac[4], mac[5],
        firmware,
        packet.sequence,
        packet.timestampUs,
        received.rssi,
        packet.imuReady,
        packet.accel[0] * accelScale, packet.accel[1] * accelScale, packet.accel[2] * accelScale,
        packet.gyro[0] * gyroScale, packet.gyro[1] * gyroScale, packet.gyro[2] * gyroScale,
        packet.buttons[0], packet.buttons[1]
    );

    std::fflush(stdout);
}

void Receiver::printStatus() {
    std::println(R"(SMARTVR_RECEIVER {{"uid":"{:02X}{:02X}{:02X}{:02X}{:02X}{:02X}","firmware_version":"0.1.0"}})",
                 receiverMac[0], receiverMac[1], receiverMac[2], receiverMac[3], receiverMac[4], receiverMac[5]);
    std::fflush(stdout);
}

void Receiver::run() {
    ReceivedPacket received;
    int64_t nextAnnouncement = 0;

    while (true) {
        if (esp_timer_get_time() >= nextAnnouncement) {
            printStatus();
            nextAnnouncement = esp_timer_get_time() + 1000000;
        }

        if (xQueueReceive(packets, &received,pdMS_TO_TICKS(100)) == pdTRUE)
            printPacket(received);
    }
}
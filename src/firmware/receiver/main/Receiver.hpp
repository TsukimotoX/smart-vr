#pragma once

#include "../../common/Radio.hpp"

#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

class Receiver {
public:
    bool init();
    void run();

private:
    struct ReceivedPacket {
        uint8_t mac[6] = {};
        int rssi = 0;

        Packet packet;
    };

    Radio radio;
    uint8_t receiverMac[6] = {};
    static QueueHandle_t packets;

    static void receivePacket(const esp_now_recv_info_t* info, const uint8_t* data, int length);
    void printPacket(const ReceivedPacket& received);
    void printStatus();
};
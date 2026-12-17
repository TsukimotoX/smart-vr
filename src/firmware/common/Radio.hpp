#pragma once

#include "esp_now.h"
#include "Packet.hpp"

class Radio {
public:
    void init();

    esp_err_t send(const uint8_t* address, const Packet& packet);
    esp_err_t broadcast(const Packet& packet);

    esp_err_t addPeer(const uint8_t* address);
    esp_err_t setReceiveCallback(esp_now_recv_cb_t callback);

private:
    uint8_t channel = 1;
    const uint8_t broadcastAddress[6] = { 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF };
};
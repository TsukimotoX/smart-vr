#include "Radio.hpp"

#include <cstring>

#include "esp_event.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "nvs_flash.h"

void Radio::init() {
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    wifi_init_config_t config = WIFI_INIT_CONFIG_DEFAULT();

    ESP_ERROR_CHECK(esp_wifi_init(&config));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));

    ESP_ERROR_CHECK(esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE));

    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(addPeer(broadcastAddress));
}

esp_err_t Radio::addPeer(const uint8_t* address) {
    if (esp_now_is_peer_exist(address)) return ESP_OK;
    esp_now_peer_info_t peer = {};
    std::memcpy(peer.peer_addr, address, 6);

    peer.channel = channel;
    peer.ifidx = WIFI_IF_STA;
    peer.encrypt = false;

    return esp_now_add_peer(&peer);
}

esp_err_t Radio::send(const uint8_t* address, const Packet& packet) { return esp_now_send(address, reinterpret_cast<const uint8_t*>(&packet), sizeof(Packet)); }
esp_err_t Radio::broadcast(const Packet& packet) { return send(broadcastAddress, packet); }
esp_err_t Radio::setReceiveCallback(esp_now_recv_cb_t callback) { return esp_now_register_recv_cb(callback); } 
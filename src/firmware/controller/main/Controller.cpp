#include "Controller.hpp"

#include "esp_log.h"
#include "esp_timer.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

void Controller::init() {
    radio.init();

    buttonsReady = buttons.init();
    imuReady = imu.init();

    ESP_LOGI("Controller", "Radio initialized");

    if (!buttonsReady)
        ESP_LOGW("Controller", "Buttons unavailable");

    if (!imuReady)
        ESP_LOGW("Controller", "IMU unavailable");
}

void Controller::run() {
    uint32_t sequence = 0;
    int64_t nextRetry = esp_timer_get_time() + 2000000;
    TickType_t lastWake = xTaskGetTickCount();

    while (true) {
        Packet packet;

        if (!imuReady && esp_timer_get_time() >= nextRetry) {
            imuReady = imu.init();

            nextRetry = esp_timer_get_time() + 2000000;
            lastWake = xTaskGetTickCount();
        }

        if (imuReady) {
            imuReady = imu.read(packet.accel, packet.gyro);

            if (!imuReady)
                nextRetry = esp_timer_get_time() + 2000000;
        }

        if (buttonsReady)
            buttons.read(packet.buttons);

        packet.imuReady = imuReady;
        packet.sequence = sequence++;
        packet.timestampUs = esp_timer_get_time();

        esp_err_t error = radio.broadcast(packet);

        if (error != ESP_OK) 
            ESP_LOGW("Controller", "Send failed: %s", esp_err_to_name(error));

        if (packet.sequence % 50 == 0)
            ESP_LOGI("Controller", "IMU: %d, Buttons: %d %d", packet.imuReady, packet.buttons[0], packet.buttons[1]);

        vTaskDelayUntil(&lastWake, pdMS_TO_TICKS(20));
    }
}
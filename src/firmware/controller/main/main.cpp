#include <string.h>
#include <initializer_list>

#include "driver/i2c.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "Packet.hpp"
#include "Radio.hpp"

static constexpr char TAG[] = "SmartVR";
static constexpr i2c_port_t I2C_PORT = I2C_NUM_0;
static constexpr gpio_num_t SDA_PIN = GPIO_NUM_21;
static constexpr gpio_num_t SCL_PIN = GPIO_NUM_22;
static constexpr uint8_t BROADCAST[] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff};

static uint8_t sensorAddress = 0x68;

static esp_err_t readRegister(uint8_t reg, uint8_t* data, size_t size)
{
    return i2c_master_write_read_device(
        I2C_PORT, sensorAddress, &reg, 1, data, size, pdMS_TO_TICKS(100)
    );
}

static void writeRegister(uint8_t reg, uint8_t value)
{
    uint8_t data[] = {reg, value};
    ESP_ERROR_CHECK(i2c_master_write_to_device(
        I2C_PORT, sensorAddress, data, sizeof(data), pdMS_TO_TICKS(100)
    ));
}

static void initSensor()
{
    i2c_config_t config = {};
    config.mode = I2C_MODE_MASTER;
    config.sda_io_num = SDA_PIN;
    config.scl_io_num = SCL_PIN;
    config.sda_pullup_en = GPIO_PULLUP_ENABLE;
    config.scl_pullup_en = GPIO_PULLUP_ENABLE;
    config.master.clk_speed = 100000;

    ESP_ERROR_CHECK(i2c_param_config(I2C_PORT, &config));
    ESP_ERROR_CHECK(i2c_driver_install(I2C_PORT, config.mode, 0, 0, 0));

    uint8_t chipId = 0;
    bool found = false;

    for (uint8_t address : {uint8_t(0x68), uint8_t(0x69)})
    {
        sensorAddress = address;

        if (readRegister(0x00, &chipId, 1) == ESP_OK && chipId == 0xD1)
        {
            found = true;
            break;
        }
    }

    if (!found)
    {
        ESP_LOGE(TAG, "BMI160 not found on I2C");
        ESP_ERROR_CHECK(ESP_ERR_NOT_FOUND);
    }

    writeRegister(0x7E, 0xB6); // Soft reset
    vTaskDelay(pdMS_TO_TICKS(100));

    writeRegister(0x7E, 0x11); // Accelerometer normal mode
    vTaskDelay(pdMS_TO_TICKS(20));

    writeRegister(0x7E, 0x15); // Gyroscope normal mode
    vTaskDelay(pdMS_TO_TICKS(100));

    writeRegister(0x40, 0x28); // Accel 100 Hz
    writeRegister(0x41, 0x03); // +/- 2 g
    writeRegister(0x42, 0x28); // Gyro 100 Hz
    writeRegister(0x43, 0x03); // +/- 250 deg/s

    ESP_LOGI(TAG, "BMI160 initialized");
}

static int16_t readInt16(const uint8_t* data)
{
    return static_cast<int16_t>(
        static_cast<uint16_t>(data[0]) | (static_cast<uint16_t>(data[1]) << 8)
    );
}

static bool readSensor(Packet& packet)
{
    uint8_t data[12];

    if (readRegister(0x0C, data, sizeof(data)) != ESP_OK)
        return false;

    for (int i = 0; i < 3; i++)
    {
        packet.gyro[i] = readInt16(&data[i * 2]);
        packet.accel[i] = readInt16(&data[6 + i * 2]);
    }

    return true;
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "SmartVR Controller started!");

    initSensor();
    initRadio();

    esp_now_peer_info_t peer = {};
    memcpy(peer.peer_addr, BROADCAST, sizeof(BROADCAST));
    peer.channel = RADIO_CHANNEL;
    peer.ifidx = WIFI_IF_STA;
    peer.encrypt = false;

    ESP_ERROR_CHECK(esp_now_add_peer(&peer));

    Packet packet = {};
    packet.magic = PACKET_MAGIC;

    while (true)
    {
        if (readSensor(packet))
        {
            packet.timestampUs = esp_timer_get_time();

            esp_err_t error = esp_now_send(
                BROADCAST, reinterpret_cast<const uint8_t*>(&packet), sizeof(packet)
            );

            if (error != ESP_OK)
                ESP_LOGW(TAG, "Send failed: %s", esp_err_to_name(error));

            packet.sequence++;
        }
        else
        {
            ESP_LOGW(TAG, "BMI160 read failed");
        }

        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

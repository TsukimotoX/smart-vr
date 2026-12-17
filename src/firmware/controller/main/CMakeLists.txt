idf_component_register(
    SRC_DIRS "." "../../common"
    INCLUDE_DIRS "." "../../common"
    REQUIRES esp_driver_spi esp_driver_gpio esp_wifi esp_event esp_netif nvs_flash esp_timer
)
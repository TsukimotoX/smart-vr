#include "Receiver.hpp"
#include "esp_log.h"

extern "C" void app_main(void) {
    Receiver receiver;

    if (!receiver.init()) {
        ESP_LOGE("Receiver", "Initialization failed");
        return;
    }

    receiver.run();
}
#include "Buttons.hpp"

bool Buttons::init() {
    for (int i = 0; i < 2; i++) {
        if (gpio_reset_pin(pins[i]) != ESP_OK) return false;
        if (gpio_set_direction(pins[i], GPIO_MODE_INPUT) != ESP_OK) return false;
        if (gpio_set_pull_mode(pins[i], GPIO_PULLUP_ONLY) != ESP_OK) return false;
    }
    return true;
}

void Buttons::read(bool states[2]) {
    for (int i = 0; i < 2; i++) {
        bool pressed = gpio_get_level(pins[i]) == 0;

        if (pressed == previous[i]) stable[i] = pressed;
        previous[i] = pressed;
        states[i] = stable[i];
    }
}
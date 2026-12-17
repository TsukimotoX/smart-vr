#pragma once

#include "driver/gpio.h"

class Buttons {
public:
    bool init();
    void read(bool states[2]);
private:
    gpio_num_t pins[2] = { GPIO_NUM_22, GPIO_NUM_23 };
    bool previous[2] = {};
    bool stable[2] = {};
};
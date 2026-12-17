#pragma once

#include "BMI160.hpp"
#include "Buttons.hpp"
#include "../../common/Radio.hpp"

class Controller {
public:
    void init();
    void run();

private:
    Radio radio;
    BMI160 imu;
    Buttons buttons;

    bool imuReady = false;
    bool buttonsReady = false;
};
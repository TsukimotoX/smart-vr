#include "Controller.hpp"

extern "C" void app_main(void)
{
    Controller controller;

    controller.init();
    controller.run();
}
#pragma once

#include <cstdint>
#include <driver/gpio.h>
#include <driver/i2c_master.h>

/* CST816S 触摸（I2C 0x15）：寄存器 0x02 起 5 字节 = 点数 + X(2) + Y(2) */
class Cst816Touch {
public:
    bool Init(gpio_num_t sda, gpio_num_t scl, uint8_t addr = 0x15);
    /* 返回 true 表示按下；(x,y) 为面板原始坐标 0~359 */
    bool Read(int* x, int* y);

private:
    i2c_master_bus_handle_t bus_ = nullptr;
    i2c_master_dev_handle_t dev_ = nullptr;
    uint8_t addr_ = 0x15;
    bool seen_frame_ = false;
    bool reported_error_ = false;
};

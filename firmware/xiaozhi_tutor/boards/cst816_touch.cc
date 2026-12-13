#include "cst816_touch.h"

#include <esp_log.h>

#define TAG "Cst816Touch"

bool Cst816Touch::Init(gpio_num_t sda, gpio_num_t scl, uint8_t addr) {
    addr_ = addr;
    i2c_master_bus_config_t bus_cfg = {};
    bus_cfg.i2c_port = I2C_NUM_0;
    bus_cfg.sda_io_num = sda;
    bus_cfg.scl_io_num = scl;
    bus_cfg.clk_source = I2C_CLK_SRC_DEFAULT;
    bus_cfg.glitch_ignore_cnt = 7;
    bus_cfg.flags.enable_internal_pullup = 1;
    if (i2c_new_master_bus(&bus_cfg, &bus_) != ESP_OK) {
        ESP_LOGE(TAG, "i2c bus init failed");
        return false;
    }
    i2c_device_config_t dev_cfg = {};
    dev_cfg.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    dev_cfg.device_address = addr_;
    dev_cfg.scl_speed_hz = 100000;
    if (i2c_master_bus_add_device(bus_, &dev_cfg, &dev_) != ESP_OK) {
        ESP_LOGE(TAG, "add device failed");
        return false;
    }
    ESP_LOGI(TAG, "I2C configured (sda=%d scl=%d addr=0x%02X), waiting for touch data", sda, scl, addr_);
    return true;
}

bool Cst816Touch::Read(int* x, int* y) {
    if (dev_ == nullptr) {
        return false;
    }
    uint8_t reg = 0x02;
    uint8_t buf[5] = {};
    esp_err_t result = i2c_master_transmit_receive(dev_, &reg, 1, buf, sizeof(buf), 10);
    if (result != ESP_OK) {
        if (!reported_error_) {
            ESP_LOGW(TAG, "register 0x02 read: %s (controller may be idle)", esp_err_to_name(result));
            reported_error_ = true;
        }
        return false;
    }
    if (!seen_frame_) {
        ESP_LOGI(TAG, "first CST816 data frame, point count=%u", unsigned(buf[0] & 0x0F));
        seen_frame_ = true;
    }
    int fingers = buf[0] & 0x0F;
    if (fingers != 1 || (buf[1] >> 6) == 1) {
        return false;
    }
    int rx = ((buf[1] & 0x0F) << 8) | buf[2];
    int ry = ((buf[3] & 0x0F) << 8) | buf[4];
    *x = rx;
    *y = ry;
    return true;
}

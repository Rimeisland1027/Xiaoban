#include "xiaoban_display.h"
#include <algorithm>

#include <esp_log.h>
#include <esp_sleep.h>
#include <esp_heap_caps.h>
#include <driver/gpio.h>
#include <lvgl.h>

#include "application.h"
#include "xiaoban_lan.h"
#include "config.h"

#define TAG "XiaobanDisplay"

LV_FONT_DECLARE(font_puhui_16_4);
LV_FONT_DECLARE(font_awesome_16_4);

XiaobanDisplay::XiaobanDisplay(esp_lcd_panel_io_handle_t panel_io, esp_lcd_panel_handle_t panel,
                               int width, int height, int offset_x, int offset_y,
                               bool mirror_x, bool mirror_y, bool swap_xy,
                               DisplayFonts fonts)
    : SpiLcdDisplay(panel_io, panel, width, height, offset_x, offset_y,
                    mirror_x, mirror_y, swap_xy, fonts) {
    if (display_ && Lock(3000)) {
#if DISPLAY_ROTATE_180
        static_assert(!DISPLAY_MIRROR_X && !DISPLAY_MIRROR_Y && !DISPLAY_SWAP_XY);
        static_assert(LV_DRAW_BUF_STRIDE_ALIGN <= 2);
        lv_display_set_user_data(display_, panel_);
        lv_display_set_flush_cb(display_, [](lv_display_t* disp, const lv_area_t* area, uint8_t* pixels) {
            auto lcd = static_cast<esp_lcd_panel_handle_t>(lv_display_get_user_data(disp));
            // Packed RGB565: reversing the bytes rotates the tile and performs
            // the SPI byte swap in one pass. The port still owns DMA completion.
            std::reverse(pixels, pixels + 2 * lv_area_get_size(area));
            if (esp_lcd_panel_draw_bitmap(lcd, DISPLAY_WIDTH - 1 - area->x2,
                    DISPLAY_HEIGHT - 1 - area->y2, DISPLAY_WIDTH - area->x1,
                    DISPLAY_HEIGHT - area->y1, pixels) != ESP_OK) {
                ESP_LOGE(TAG, "LCD tile transfer failed");
                lv_display_flush_ready(disp);
            }
        });
        ESP_LOGI(TAG, "Software rotation 180, native panel orientation");
#endif
        BuildScene();
        BuildDrawer();
        Unlock();
    }
}

void XiaobanDisplay::SetupUI() {
    SpiLcdDisplay::SetupUI();
    BuildDrawer();
}

void XiaobanDisplay::BuildDrawer() {
    if (drawer_ != nullptr) {
        return;
    }
    /* 顶部抽屉：初始藏在屏幕上方外面（y = -140） */
    drawer_ = lv_obj_create(lv_layer_top());
    lv_obj_set_size(drawer_, 300, 184);
    lv_obj_set_pos(drawer_, 30, -192);
    lv_obj_set_style_radius(drawer_, 34, 0);
    lv_obj_set_style_bg_color(drawer_, lv_color_hex(0x101418), 0);
    lv_obj_set_style_bg_opa(drawer_, LV_OPA_COVER, 0);
    lv_obj_set_style_border_color(drawer_, lv_color_hex(0xFFFFFF), 0);
    lv_obj_set_style_border_width(drawer_, 2, 0);
    lv_obj_set_style_pad_all(drawer_, 10, 0);
    lv_obj_clear_flag(drawer_, LV_OBJ_FLAG_SCROLLABLE);

    /* 标题 */
    lv_obj_t* title = lv_label_create(drawer_);
    network_label_ = title;
    lv_obj_set_width(title, 226);
    lv_obj_set_style_text_align(title, LV_TEXT_ALIGN_CENTER, 0);
    lv_label_set_text(title, "正在搜索服务器");
    auto search = lv_button_create(drawer_);
    lv_obj_set_size(search, 170, 36);
    lv_obj_align(search, LV_ALIGN_TOP_MID, 0, 50);
    lv_obj_set_style_bg_color(search,lv_color_hex(0x286b5a),0);
    lv_obj_add_event_cb(search, [](lv_event_t*) { xiaoban_lan::Reset(); }, LV_EVENT_CLICKED, nullptr);
    auto label = lv_label_create(search);
    lv_obj_set_style_text_font(label, &font_puhui_16_4, 0);
    lv_label_set_text(label, "重新搜索服务器");
    lv_obj_center(label);
    lv_obj_set_style_text_color(title, lv_color_hex(0xFFFFFF), 0);
    lv_obj_set_style_text_font(title, &font_puhui_16_4, 0);
    lv_obj_align(title, LV_ALIGN_TOP_MID, 0, 0);

    /* WiFi 按钮 */
    lv_obj_t* wifi_btn = lv_button_create(drawer_);
    lv_obj_set_size(wifi_btn, 122, 62);
    lv_obj_align(wifi_btn, LV_ALIGN_BOTTOM_LEFT, 4, -2);
    lv_obj_set_style_radius(wifi_btn, 24, 0);
    lv_obj_set_style_bg_color(wifi_btn, lv_color_hex(0x2F7CF6), 0);
    lv_obj_add_event_cb(wifi_btn, OnWifiClicked, LV_EVENT_CLICKED, this);
    lv_obj_t* wifi_label = lv_label_create(wifi_btn);
    lv_label_set_text(wifi_label, "Wi-Fi 配网");
    lv_obj_set_style_text_font(wifi_label, &font_puhui_16_4, 0);
    lv_obj_center(wifi_label);

    /* 关机按钮 */
    lv_obj_t* power_btn = lv_button_create(drawer_);
    lv_obj_set_size(power_btn, 122, 62);
    lv_obj_align(power_btn, LV_ALIGN_BOTTOM_RIGHT, -4, -2);
    lv_obj_set_style_radius(power_btn, 24, 0);
    lv_obj_set_style_bg_color(power_btn, lv_color_hex(0x8B1E1E), 0);
    lv_obj_add_event_cb(power_btn, OnPowerClicked, LV_EVENT_CLICKED, this);
    lv_obj_t* power_label = lv_label_create(power_btn);
    lv_label_set_text(power_label, "关机");
    lv_obj_set_style_text_font(power_label, &font_puhui_16_4, 0);
    lv_obj_center(power_label);

    ESP_LOGI(TAG, "drawer built");
}

void XiaobanDisplay::OpenDrawer(bool open) {
    if (drawer_ == nullptr || open == drawer_open_) {
        return;
    }
    drawer_open_ = open;
    if (open) {
        network_refresh_ = 0;
        lv_obj_move_foreground(drawer_);
    }
    lv_anim_t a;
    lv_anim_init(&a);
    lv_anim_set_var(&a, drawer_);
    lv_anim_set_values(&a, lv_obj_get_y(drawer_), open ? 56 : -192);
    lv_anim_set_duration(&a, 220);
    lv_anim_set_exec_cb(&a, [](void* obj, int32_t v) {
        lv_obj_set_y((lv_obj_t*)obj, v);
    });
    lv_anim_start(&a);
}

void XiaobanDisplay::OnWifiClicked(lv_event_t* e) {
    auto self = static_cast<XiaobanDisplay*>(lv_event_get_user_data(e));
    self->OpenDrawer(false);
    if (self->on_wifi_) {
        self->on_wifi_();
    }
}

void XiaobanDisplay::OnPowerClicked(lv_event_t* e) {
    auto self = static_cast<XiaobanDisplay*>(lv_event_get_user_data(e));
    ESP_LOGW(TAG, "power off requested");
    self->OpenDrawer(false);
    /* BOOT 键（低电平）唤醒 */
    esp_sleep_enable_ext0_wakeup((gpio_num_t)BOOT_BUTTON_GPIO, 0);
    vTaskDelay(pdMS_TO_TICKS(200));
    esp_deep_sleep_start();
}

lv_obj_t* XiaobanDisplay::CreateModal() {
    CloseModal();
    OpenDrawer(false);
    modal_ = lv_obj_create(lv_layer_top());
    lv_obj_remove_style_all(modal_);
    lv_obj_set_size(modal_, 360, 360);
    lv_obj_set_style_bg_color(modal_, lv_color_hex(0xF4F1E6), 0);
    lv_obj_set_style_bg_opa(modal_, LV_OPA_COVER, 0);
    lv_obj_clear_flag(modal_, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_clear_flag(modal_, LV_OBJ_FLAG_GESTURE_BUBBLE);
    return modal_;
}

void XiaobanDisplay::CloseModal() {
    if (modal_) {
        lv_obj_delete(modal_);
        modal_ = nullptr;
    }
}

void XiaobanDisplay::IndevRead(lv_indev_t* indev, lv_indev_data_t* data) {
    auto self = static_cast<XiaobanDisplay*>(lv_indev_get_user_data(indev));
    data->state = LV_INDEV_STATE_RELEASED;
    if (self == nullptr || self->touch_ == nullptr) {
        return;
    }

    // CST816 抬手时没有坐标，使用最后一次按下的采样计算滑动方向。
    bool pressed = self->touch_->Read(&self->last_x_, &self->last_y_);
    if (pressed && DISPLAY_ROTATE_180) {
        self->last_x_ = self->width_ - 1 - self->last_x_;
        self->last_y_ = self->height_ - 1 - self->last_y_;
    }
    data->point.x = self->last_x_;
    data->point.y = self->last_y_;
    data->state = pressed ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
    if (pressed && !self->was_pressed_) {
        self->start_x_ = self->last_x_;
        self->start_y_ = self->last_y_;
    } else if (!pressed && self->was_pressed_ && !self->modal_) {
        const int dx = self->last_x_ - self->start_x_;
        const int dy = self->last_y_ - self->start_y_;
        const bool vertical = abs(dy) > abs(dx);
        const bool inside = self->start_x_ >= 30 && self->start_x_ <= 330 &&
                            self->start_y_ >= 56 && self->start_y_ <= 240;
        const bool tap_outside = !inside && abs(dx) < 20 && abs(dy) < 20;
        if (self->drawer_open_ && ((vertical && dy < -30) || tap_outside)) {
            lv_indev_wait_release(indev);
            self->OpenDrawer(false);
        } else if (!self->drawer_open_ && self->start_y_ < 120 && vertical && dy > 40) {
            lv_indev_wait_release(indev);
            self->OpenDrawer(true);
        } else if (!self->drawer_open_ && self->start_y_ >= 94 &&
                   (self->view_ == View::Reader || self->view_ == View::Choice) &&
                   abs(dx) > 42 && abs(dx) > abs(dy) * 2) {
            lv_indev_wait_release(indev);
            self->ChangePage(dx < 0 ? 1 : -1);
        }
    }
    self->was_pressed_ = pressed;
}

void XiaobanDisplay::InitDrawer() {
    if (drawer_ == nullptr) {
        BuildDrawer();
    }
}

void XiaobanDisplay::StartTouch(Cst816Touch* touch, std::function<void()> on_wifi) {
    if (!Lock(3000)) {
        ESP_LOGE(TAG, "could not lock LVGL to start touch");
        return;
    }
    touch_ = touch;
    on_wifi_ = std::move(on_wifi);
    lv_timer_create([](lv_timer_t* t) {
        auto self = static_cast<XiaobanDisplay*>(lv_timer_get_user_data(t));
        self->BuildDrawer();
        lv_indev_t* indev = lv_indev_create();
        lv_indev_set_type(indev, LV_INDEV_TYPE_POINTER);
        lv_indev_set_read_cb(indev, IndevRead);
        lv_indev_set_user_data(indev, self);
        lv_timer_del(t);
    }, 80, this);
    Unlock();
}

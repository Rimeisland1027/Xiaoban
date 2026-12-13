#pragma once

#include <lvgl.h>

LV_FONT_DECLARE(font_puhui_16_4);
LV_FONT_DECLARE(font_puhui_20_4);

namespace XiaobanModal {
inline lv_obj_t* Label(lv_obj_t* parent, const char* text, int x, int y, int width,
                       bool title = false) {
    auto* label = lv_label_create(parent);
    lv_obj_set_pos(label, x, y);
    lv_obj_set_width(label, width);
    lv_obj_set_style_text_font(label, title ? &font_puhui_20_4 : &font_puhui_16_4, 0);
    lv_obj_set_style_text_color(label, lv_color_hex(0x263E34), 0);
    lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
    lv_label_set_text(label, text);
    return label;
}

inline lv_obj_t* Button(lv_obj_t* parent, const char* text, int x, int y, int w, int h,
                        lv_event_cb_t callback, void* context = nullptr, bool primary = false) {
    auto* button = lv_button_create(parent);
    lv_obj_set_pos(button, x, y);
    lv_obj_set_size(button, w, h);
    lv_obj_set_style_radius(button, 10, 0);
    lv_obj_set_style_shadow_width(button, 0, 0);
    lv_obj_set_style_bg_color(button, lv_color_hex(primary ? 0x285D49 : 0xDCE8DB), 0);
    lv_obj_set_style_pad_all(button, 0, 0);
    auto* label = lv_label_create(button);
    // The CJK font does not include every ASCII punctuation mark used by Wi-Fi keys.
    lv_obj_set_style_text_font(label,
        static_cast<unsigned char>(text[0]) < 128 ? LV_FONT_DEFAULT : &font_puhui_16_4, 0);
    lv_obj_set_style_text_color(label, lv_color_hex(primary ? 0xFCF9EE : 0x263E34), 0);
    lv_label_set_text(label, text);
    lv_obj_center(label);
    lv_obj_add_event_cb(button, callback, LV_EVENT_CLICKED, context);
    return button;
}
}

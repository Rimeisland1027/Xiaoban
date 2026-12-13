#pragma once
#include <lvgl.h>

// Supplement the board font with two horizontal strokes and a 16x16 氵+邑.
inline const lv_font_t* ReviewFont(const lv_font_t& base) {
    static const uint8_t bits[] = {
        0xff,0xff, 0xff,0xff,0xff,0xff,
        0x40,0x00, 0x23,0xfc, 0x12,0x04, 0x02,0x04,
        0x83,0xfc, 0x40,0x00, 0x20,0x00, 0x07,0xfe,
        0x04,0x42, 0x14,0x42, 0x27,0xfe, 0x24,0x00,
        0x44,0x00, 0x44,0x01, 0x83,0xfe, 0x00,0x00
    };
    static const lv_font_fmt_txt_glyph_dsc_t glyphs[] = {
        {}, {0,256,16,1,0,7}, {2,256,16,2,0,7}, {6,320,16,16,2,1}
    };
    static const lv_font_fmt_txt_cmap_t maps[] = {
        {0x2013,2,1,nullptr,nullptr,0,LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY},
        {0x6d65,1,3,nullptr,nullptr,0,LV_FONT_FMT_TXT_CMAP_FORMAT0_TINY}
    };
    static const auto data = [] {
        lv_font_fmt_txt_dsc_t d{};
        d.glyph_bitmap = bits; d.glyph_dsc = glyphs; d.cmaps = maps;
        d.cmap_num = 2; d.bpp = 1;
        return d;
    }();
    static const auto extra = [] {
        lv_font_t f{};
        f.get_glyph_dsc = lv_font_get_glyph_dsc_fmt_txt;
        f.get_glyph_bitmap = lv_font_get_bitmap_fmt_txt;
        f.line_height = 24; f.base_line = 5; f.dsc = &data;
        return f;
    }();
    static const auto with_extra = [](lv_font_t f) { f.fallback = &extra; return f; };
    static const auto small = with_extra(font_puhui_16_4);
    static const auto large = with_extra(font_puhui_20_4);
    return &base == &font_puhui_16_4 ? &small : &large;
}
